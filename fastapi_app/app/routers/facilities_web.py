from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import (
    AppRoles,
    CreditFacilityRequest,
    CreditRequestStatus,
    CreditType,
    User,
)
from app.security import flash, require_roles, require_user
from app.services.accounting import log_audit
from app.templating import render

router = APIRouter(prefix="/facilities", tags=["Web Credit Facilities"])


@router.get("")
def facilities_pipeline(
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    facilities = (
        db.query(CreditFacilityRequest)
        .options(
            joinedload(CreditFacilityRequest.created_by),
            joinedload(CreditFacilityRequest.reviewed_by),
        )
        .order_by(CreditFacilityRequest.created_at.desc())
        .all()
    )
    total_requested = sum((Decimal(str(f.requested_amount)) for f in facilities), Decimal("0.00"))
    total_approved = sum(
        (
            Decimal(str(f.approved_amount or 0))
            for f in facilities
            if f.status == CreditRequestStatus.Approved
        ),
        Decimal("0.00"),
    )
    pending_count = sum(
        1
        for f in facilities
        if f.status in (CreditRequestStatus.Submitted, CreditRequestStatus.PendingReview)
    )
    return render(
        request,
        "facilities/index.html",
        {
            "title": "Credit Facility Pipeline",
            "section_name": "Credit Origination",
            "facilities": facilities,
            "credit_types": [c.value for c in CreditType],
            "total_requested": total_requested,
            "total_approved": total_approved,
            "pending_count": pending_count,
            "can_review": current_user.has_any_role(
                AppRoles.ADMIN,
                AppRoles.APPROVER,
                AppRoles.CHECKER,
                AppRoles.CREDIT_OFFICER,
                AppRoles.BRANCH_MANAGER,
            ),
        },
        db=db,
        current_user=current_user,
    )


@router.post("/create")
def originate_facility(
    request: Request,
    customer_name: str = Form(...),
    product_type: str = Form(...),
    credit_type: str = Form(default="WorkingCapital"),
    business_sector: str = Form(default="Commerce"),
    requested_amount: Decimal = Form(...),
    purpose: str = Form(...),
    guarantor_name: Optional[str] = Form(default=None),
    guarantor_phone: Optional[str] = Form(default=None),
    business_address: Optional[str] = Form(default=None),
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    if requested_amount <= 0:
        flash(request, "Requested facility amount must be strictly positive.", "danger")
        return RedirectResponse(url="/facilities", status_code=303)

    seq = db.query(CreditFacilityRequest).count() + 45
    ref = f"CFR-{datetime.now(timezone.utc).year}-{seq:04d}"
    fac = CreditFacilityRequest(
        reference_number=ref,
        customer_name=customer_name.strip(),
        product_type=product_type.strip(),
        credit_type=CreditType(credit_type),
        business_sector=business_sector.strip() or "Commerce",
        requested_amount=requested_amount,
        purpose=purpose.strip(),
        guarantor_name=guarantor_name,
        guarantor_phone=guarantor_phone,
        business_address=business_address,
        status=CreditRequestStatus.Submitted,
        created_by_id=current_user.id,
    )
    db.add(fac)
    log_audit(
        db,
        action="FacilityOriginated",
        entity_type="CreditFacilityRequest",
        entity_id=ref,
        description=f"Originated credit facility application {ref} for {fac.customer_name}.",
        performed_by_user_id=current_user.id,
    )
    db.commit()
    flash(request, f"Credit facility application {ref} submitted to Credit Committee.", "success")
    return RedirectResponse(url="/facilities", status_code=303)


@router.post("/{facility_id}/decide")
def decide_facility_web(
    facility_id: int,
    request: Request,
    status: str = Form(...),
    approved_amount: Optional[Decimal] = Form(default=None),
    review_notes: Optional[str] = Form(default=None),
    current_user: User = Depends(
        require_roles(
            AppRoles.ADMIN,
            AppRoles.APPROVER,
            AppRoles.CHECKER,
            AppRoles.CREDIT_OFFICER,
            AppRoles.BRANCH_MANAGER,
        )
    ),
    db: Session = Depends(get_db),
):
    fac = db.query(CreditFacilityRequest).filter(CreditFacilityRequest.id == facility_id).first()
    if not fac:
        flash(request, "Facility application was not found.", "danger")
        return RedirectResponse(url="/facilities", status_code=303)

    new_status = CreditRequestStatus(status)
    fac.status = new_status
    if new_status == CreditRequestStatus.Approved:
        fac.approved_amount = (
            approved_amount if approved_amount and approved_amount > 0 else fac.requested_amount
        )
    fac.review_notes = review_notes
    fac.reviewed_by_id = current_user.id
    fac.reviewed_at = datetime.now(timezone.utc)

    log_audit(
        db,
        action=f"Facility{new_status.value}",
        entity_type="CreditFacilityRequest",
        entity_id=fac.reference_number,
        description=f"Transitioned facility {fac.reference_number} ({fac.customer_name}) to {new_status.value}.",
        performed_by_user_id=current_user.id,
        notes=review_notes,
    )
    db.commit()
    flash(
        request,
        f"Facility {fac.reference_number} updated to {new_status.value}.",
        "success",
    )
    return RedirectResponse(url="/facilities", status_code=303)
