from __future__ import annotations

from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.models import (
    AppRoles,
    ApprovalStatus,
    AuditTrailEntry,
    LedgerEntry,
    ProfileApprovalRequest,
    ProfileApprovalType,
    User,
    UserAccount,
    UserType,
)
from app.security import flash, require_roles, require_user
from app.services.accounting import log_audit
from app.services.exports import export_csv, export_excel, export_pdf
from app.services.profiles import process_profile_approval
from app.templating import render

router = APIRouter(tags=["Web Profiles & Audit"])


@router.get("/profiles")
def profiles_directory(
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.last_name.asc(), User.first_name.asc()).all()
    balance_rows = (
        db.query(UserAccount.owner_user_id, func.sum(UserAccount.current_balance))
        .filter(UserAccount.owner_user_id.isnot(None))
        .group_by(UserAccount.owner_user_id)
        .all()
    )
    balances = {uid: Decimal(str(bal or 0)) for uid, bal in balance_rows if uid}

    pending_approvals = (
        db.query(ProfileApprovalRequest)
        .options(joinedload(ProfileApprovalRequest.requested_by_user))
        .filter(ProfileApprovalRequest.status == ApprovalStatus.Pending)
        .order_by(ProfileApprovalRequest.created_at.desc())
        .all()
    )

    return render(
        request,
        "profiles/index.html",
        {
            "title": "Client & Staff Profiles",
            "section_name": "Clients & Governance",
            "users": users,
            "balances": balances,
            "pending_approvals": pending_approvals,
        },
        db=db,
        current_user=current_user,
    )


@router.get("/profiles/create")
def create_profile_form(
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    return render(
        request,
        "profiles/request.html",
        {
            "title": "Enroll Profile",
            "section_name": "Clients & Governance",
            "request_type": ProfileApprovalType.Create.value,
            "form_data": {"requested_roles": AppRoles.RELATIONSHIP_OFFICER, "user_type": "Customer"},
            "user_types": [u.value for u in UserType],
            "all_roles": AppRoles.ALL_ROLES,
        },
        db=db,
        current_user=current_user,
    )


@router.post("/profiles/create")
def create_profile_submit(
    request: Request,
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: str = Form(...),
    phone_number: Optional[str] = Form(default=None),
    national_id: Optional[str] = Form(default=None),
    branch_code: Optional[str] = Form(default=None),
    department: Optional[str] = Form(default=None),
    designation: Optional[str] = Form(default=None),
    user_type: str = Form(default="Customer"),
    account_role_type: Optional[str] = Form(default=None),
    requested_roles: str = Form(default=""),
    city: Optional[str] = Form(default=None),
    country: Optional[str] = Form(default=None),
    address: Optional[str] = Form(default=None),
    notes: Optional[str] = Form(default=None),
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    req = ProfileApprovalRequest(
        request_type=ProfileApprovalType.Create,
        status=ApprovalStatus.Pending,
        requested_by_user_id=current_user.id,
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        email=email.strip().lower(),
        phone_number=phone_number,
        national_id=national_id,
        branch_code=branch_code,
        department=department,
        designation=designation,
        user_type=UserType(user_type) if user_type else UserType.Customer,
        account_role_type=account_role_type or None,
        requested_roles=requested_roles,
        city=city,
        country=country,
        address=address,
        notes=notes,
    )
    db.add(req)
    db.flush()
    log_audit(
        db,
        action="ProfileRequestCreated",
        entity_type="ProfileApprovalRequest",
        entity_id=str(req.id),
        description=f"Submitted profile enrollment request for {req.first_name} {req.last_name}.",
        performed_by_user_id=current_user.id,
        notes=notes,
    )
    db.commit()
    flash(request, "Profile enrollment request submitted to the Approval Queue.", "success")
    return RedirectResponse(url="/profiles", status_code=303)


@router.get("/profiles/approvals/queue")
def profile_approvals_queue(
    request: Request,
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    pending = (
        db.query(ProfileApprovalRequest)
        .options(joinedload(ProfileApprovalRequest.requested_by_user))
        .filter(ProfileApprovalRequest.status == ApprovalStatus.Pending)
        .order_by(ProfileApprovalRequest.created_at.desc())
        .all()
    )
    return render(
        request,
        "profiles/approvals.html",
        {
            "title": "Profile Approvals",
            "section_name": "Clients & Governance",
            "pending": pending,
        },
        db=db,
        current_user=current_user,
    )


@router.post("/profiles/approvals/{request_id}/decide")
def decide_profile_web(
    request_id: int,
    request: Request,
    approved: str = Form(default="true"),
    notes: Optional[str] = Form(default=None),
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    is_approved = approved.lower() == "true"
    try:
        process_profile_approval(db, request_id, current_user, is_approved, notes)
        db.commit()
        flash(
            request,
            "Profile approval authorized and identity changes applied."
            if is_approved
            else "Profile request rejected and returned to maker.",
            "success",
        )
    except ValueError as exc:
        db.rollback()
        flash(request, str(exc), "danger")
    return RedirectResponse(url="/profiles/approvals/queue", status_code=303)


@router.get("/profiles/{user_id}/edit")
def edit_profile_form(
    user_id: str,
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Profile not found.")
    form_data = {
        "target_user_id": target.id,
        "first_name": target.first_name,
        "last_name": target.last_name,
        "email": target.email,
        "phone_number": target.phone_number or "",
        "national_id": target.national_id or "",
        "branch_code": target.branch_code or "",
        "department": target.department or "",
        "designation": target.designation or "",
        "user_type": target.user_type.value,
        "account_role_type": target.account_role_type or "",
        "requested_roles": ",".join(target.role_names),
        "city": target.city or "",
        "country": target.country or "",
        "address": target.address or "",
        "notes": "",
    }
    return render(
        request,
        "profiles/request.html",
        {
            "title": "Amend Profile",
            "section_name": "Clients & Governance",
            "request_type": ProfileApprovalType.Edit.value,
            "form_data": form_data,
            "user_types": [u.value for u in UserType],
            "all_roles": AppRoles.ALL_ROLES,
        },
        db=db,
        current_user=current_user,
    )


@router.post("/profiles/{user_id}/edit")
def edit_profile_submit(
    user_id: str,
    request: Request,
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: str = Form(...),
    phone_number: Optional[str] = Form(default=None),
    national_id: Optional[str] = Form(default=None),
    branch_code: Optional[str] = Form(default=None),
    department: Optional[str] = Form(default=None),
    designation: Optional[str] = Form(default=None),
    user_type: str = Form(default="Customer"),
    account_role_type: Optional[str] = Form(default=None),
    requested_roles: str = Form(default=""),
    city: Optional[str] = Form(default=None),
    country: Optional[str] = Form(default=None),
    address: Optional[str] = Form(default=None),
    notes: Optional[str] = Form(default=None),
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    req = ProfileApprovalRequest(
        request_type=ProfileApprovalType.Edit,
        status=ApprovalStatus.Pending,
        target_user_id=user_id,
        requested_by_user_id=current_user.id,
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        email=email.strip().lower(),
        phone_number=phone_number,
        national_id=national_id,
        branch_code=branch_code,
        department=department,
        designation=designation,
        user_type=UserType(user_type) if user_type else UserType.Customer,
        account_role_type=account_role_type or None,
        requested_roles=requested_roles,
        city=city,
        country=country,
        address=address,
        notes=notes,
    )
    db.add(req)
    db.flush()
    log_audit(
        db,
        action="ProfileRequestUpdated",
        entity_type="ProfileApprovalRequest",
        entity_id=str(req.id),
        description=f"Submitted profile amendment request for {req.first_name} {req.last_name}.",
        performed_by_user_id=current_user.id,
        target_user_id=user_id,
        notes=notes,
    )
    db.commit()
    flash(request, "Profile amendment submitted to the Approval Queue.", "success")
    return RedirectResponse(url="/profiles", status_code=303)


@router.post("/profiles/{user_id}/delete")
def delete_profile_request(
    user_id: str,
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Profile not found.")
    req = ProfileApprovalRequest(
        request_type=ProfileApprovalType.Delete,
        status=ApprovalStatus.Pending,
        target_user_id=target.id,
        requested_by_user_id=current_user.id,
        first_name=target.first_name,
        last_name=target.last_name,
        email=target.email,
        notes="Profile archival / deactivation request",
    )
    db.add(req)
    db.flush()
    log_audit(
        db,
        action="ProfileRequestDeleted",
        entity_type="ProfileApprovalRequest",
        entity_id=str(req.id),
        description=f"Submitted profile archival request for {target.full_name}.",
        performed_by_user_id=current_user.id,
        target_user_id=target.id,
    )
    db.commit()
    flash(request, "Profile archival request submitted for supervisory approval.", "success")
    return RedirectResponse(url="/profiles", status_code=303)


@router.post("/profiles/{user_id}/reset-password")
def reset_password_request(
    user_id: str,
    request: Request,
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Profile not found.")
    req = ProfileApprovalRequest(
        request_type=ProfileApprovalType.PasswordReset,
        status=ApprovalStatus.Pending,
        target_user_id=target.id,
        requested_by_user_id=current_user.id,
        first_name=target.first_name,
        last_name=target.last_name,
        email=target.email,
        notes="Credential reset pending dual-admin approval.",
    )
    db.add(req)
    db.flush()
    log_audit(
        db,
        action="PasswordResetRequest",
        entity_type="ProfileApprovalRequest",
        entity_id=str(req.id),
        description=f"Submitted credential reset request for {target.full_name}.",
        performed_by_user_id=current_user.id,
        target_user_id=target.id,
    )
    db.commit()
    flash(request, "Credential reset request submitted for approval.", "success")
    return RedirectResponse(url="/profiles", status_code=303)


@router.get("/profiles/{user_id}")
def profile_dossier(
    user_id: str,
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Profile not found.")
    accounts = (
        db.query(UserAccount)
        .filter(UserAccount.owner_user_id == target.id)
        .order_by(UserAccount.account_role_type.asc())
        .all()
    )
    acct_ids = [a.id for a in accounts]
    entries = []
    if acct_ids:
        entries = (
            db.query(LedgerEntry)
            .options(joinedload(LedgerEntry.account))
            .filter(
                or_(
                    LedgerEntry.account_id.in_(acct_ids),
                    LedgerEntry.counter_account_id.in_(acct_ids),
                )
            )
            .order_by(LedgerEntry.created_at.desc(), LedgerEntry.id.desc())
            .all()
        )

    tx_rows = []
    for e in entries:
        is_debit = "DEBIT" in e.entry_type.upper()
        tx_rows.append(
            {
                "date": e.created_at,
                "reference": e.reference_number,
                "narrative": e.narrative,
                "entry_type": e.entry_type,
                "debit": e.amount if is_debit else Decimal("0.00"),
                "credit": Decimal("0.00") if is_debit else e.amount,
                "balance_after": e.running_balance,
            }
        )

    aggregate_balance = sum((Decimal(str(a.current_balance)) for a in accounts), Decimal("0.00"))
    return render(
        request,
        "profiles/details.html",
        {
            "title": f"{target.full_name} — Dossier",
            "section_name": "Clients & Governance",
            "profile": target,
            "accounts": accounts,
            "tx_rows": tx_rows,
            "aggregate_balance": aggregate_balance,
        },
        db=db,
        current_user=current_user,
    )


@router.get("/profiles/{user_id}/export")
def export_profile_transactions(
    user_id: str,
    format: str = Query(default="csv", pattern="^(csv|excel|pdf)$"),
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Profile not found.")
    accounts = db.query(UserAccount).filter(UserAccount.owner_user_id == target.id).all()
    acct_ids = [a.id for a in accounts]
    entries = (
        db.query(LedgerEntry)
        .filter(
            or_(
                LedgerEntry.account_id.in_(acct_ids),
                LedgerEntry.counter_account_id.in_(acct_ids),
            )
        )
        .order_by(LedgerEntry.created_at.desc())
        .all()
        if acct_ids
        else []
    )
    rows = []
    for e in entries:
        is_debit = "DEBIT" in e.entry_type.upper()
        rows.append(
            {
                "Date": e.created_at.strftime("%Y-%m-%d"),
                "Reference": e.reference_number,
                "Narration": e.narrative,
                "Type": e.entry_type,
                "Debit": f"{settings.currency_code} {e.amount:,.2f}" if is_debit else "0.00",
                "Credit": "0.00" if is_debit else f"{settings.currency_code} {e.amount:,.2f}",
                "Balance After": f"{settings.currency_code} {e.running_balance:,.2f}",
            }
        )

    slug = f"{target.first_name}_{target.last_name}".strip("_").replace(" ", "_") or "profile"
    if format == "csv":
        return Response(
            content=export_csv(rows),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{slug}_statement.csv"'},
        )
    if format == "excel":
        return Response(
            content=export_excel(rows, sheet_title="Account Statement"),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{slug}_statement.xlsx"'},
        )
    return Response(
        content=export_pdf(rows, report_title=f"Statement of Account — {target.full_name}"),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{slug}_statement.pdf"'},
    )


@router.get("/audit-trail")
def audit_trail_page(
    request: Request,
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    events = (
        db.query(AuditTrailEntry)
        .options(
            joinedload(AuditTrailEntry.performed_by_user),
            joinedload(AuditTrailEntry.target_user),
        )
        .order_by(AuditTrailEntry.created_at.desc())
        .limit(200)
        .all()
    )
    return render(
        request,
        "profiles/audit.html",
        {
            "title": "Compliance Audit Trail",
            "section_name": "Governance & Admin",
            "events": events,
        },
        db=db,
        current_user=current_user,
    )
