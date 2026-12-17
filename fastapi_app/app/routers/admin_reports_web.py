from __future__ import annotations

from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Form, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.models import (
    AccountRoleType,
    AppRoles,
    CreditFacilityRequest,
    KycFieldConfiguration,
    Role,
    ScreenViewType,
    User,
    UserAccount,
)
from app.security import flash, require_roles, require_user
from app.services.exports import export_csv, export_excel, export_pdf
from app.templating import render

router = APIRouter(tags=["Web Admin & Reports"])


@router.get("/admin/management")
def admin_operations_hub(
    request: Request,
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    return render(
        request,
        "admin/management.html",
        {
            "title": "Operations Hub",
            "section_name": "Governance & Admin",
        },
        db=db,
        current_user=current_user,
    )


@router.get("/admin/roles")
def admin_roles_page(
    request: Request,
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    roles = db.query(Role).order_by(Role.name.asc()).all()
    return render(
        request,
        "admin/roles.html",
        {
            "title": "Roles & Hierarchy",
            "section_name": "Governance & Admin",
            "roles": roles,
            "core_roles": set(AppRoles.ALL_ROLES),
        },
        db=db,
        current_user=current_user,
    )


@router.post("/admin/roles/create")
def admin_create_role(
    request: Request,
    role_name: str = Form(...),
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    trimmed = role_name.strip()
    if not trimmed:
        flash(request, "Role identifier is required.", "danger")
        return RedirectResponse(url="/admin/roles", status_code=303)

    if db.query(Role).filter(Role.name == trimmed).first():
        flash(request, f"Role '{trimmed}' already exists.", "danger")
    else:
        db.add(Role(name=trimmed))
        db.commit()
        flash(request, f"Security role '{trimmed}' provisioned.", "success")
    return RedirectResponse(url="/admin/roles", status_code=303)


@router.post("/admin/roles/{role_id}/delete")
def admin_delete_role(
    role_id: int,
    request: Request,
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        flash(request, "Role not found.", "danger")
    else:
        name = role.name
        db.delete(role)
        db.commit()
        flash(request, f"Role '{name}' removed.", "success")
    return RedirectResponse(url="/admin/roles", status_code=303)


@router.get("/admin/gl-accounts")
def admin_gl_accounts(
    request: Request,
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    accounts = (
        db.query(UserAccount)
        .filter(UserAccount.account_role_type == AccountRoleType.GeneralLedger)
        .order_by(UserAccount.account_number.asc())
        .all()
    )
    return render(
        request,
        "admin/gl_accounts.html",
        {
            "title": "GL Control Accounts",
            "section_name": "Governance & Admin",
            "accounts": accounts,
        },
        db=db,
        current_user=current_user,
    )


@router.post("/admin/gl-accounts/save")
def admin_save_gl_account(
    request: Request,
    id: Optional[int] = Form(default=None),
    account_name: str = Form(...),
    account_number: str = Form(...),
    is_active: bool = Form(default=False),
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    name = account_name.strip()
    number = account_number.strip().upper()
    if not name or not number:
        flash(request, "Account designation and GL chart code are required.", "danger")
        return RedirectResponse(url="/admin/gl-accounts", status_code=303)

    acct = (
        db.query(UserAccount)
        .filter(
            UserAccount.id == id,
            UserAccount.account_role_type == AccountRoleType.GeneralLedger,
        )
        .first()
        if id
        else None
    )
    if acct is None:
        acct = UserAccount(
            account_role_type=AccountRoleType.GeneralLedger,
            account_number=number,
            account_name=name,
            current_balance=Decimal("0.00"),
            is_active=is_active,
        )
        db.add(acct)
        flash(request, f"General Ledger control account {number} created.", "success")
    else:
        acct.account_name = name
        acct.account_number = number
        acct.is_active = is_active
        flash(request, f"General Ledger control account {number} updated.", "success")
    db.commit()
    return RedirectResponse(url="/admin/gl-accounts", status_code=303)


@router.post("/admin/gl-accounts/{account_id}/toggle")
def admin_toggle_gl_account(
    account_id: int,
    request: Request,
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    acct = (
        db.query(UserAccount)
        .filter(
            UserAccount.id == account_id,
            UserAccount.account_role_type == AccountRoleType.GeneralLedger,
        )
        .first()
    )
    if acct:
        acct.is_active = not acct.is_active
        db.commit()
        flash(
            request,
            f"GL account {acct.account_number} {'enabled' if acct.is_active else 'disabled'}.",
            "success",
        )
    return RedirectResponse(url="/admin/gl-accounts", status_code=303)


@router.get("/admin/parameterization")
def admin_parameterization_page(
    request: Request,
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    fields = (
        db.query(KycFieldConfiguration)
        .order_by(KycFieldConfiguration.section.asc(), KycFieldConfiguration.label.asc())
        .all()
    )
    return render(
        request,
        "admin/parameterization.html",
        {
            "title": "KYC Parameterization",
            "section_name": "Governance & Admin",
            "fields": fields,
            "role_choices": [
                AppRoles.RELATIONSHIP_OFFICER,
                AppRoles.CREDIT_OFFICER,
                AppRoles.CHECKER,
                AppRoles.APPROVER,
                AppRoles.ADMIN,
            ],
            "view_types": [v.value for v in ScreenViewType],
        },
        db=db,
        current_user=current_user,
    )


@router.post("/admin/parameterization")
async def admin_update_parameterization(
    request: Request,
    current_user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    form = await request.form()
    fields = db.query(KycFieldConfiguration).all()
    for f in fields:
        role_val = form.get(f"role_{f.id}")
        view_val = form.get(f"view_{f.id}")
        if role_val:
            f.role_name = str(role_val)
        if view_val:
            f.view_type = ScreenViewType(str(view_val))
        f.is_required = form.get(f"req_{f.id}") == "on"
        f.is_enabled = form.get(f"en_{f.id}") == "on"

    db.commit()
    flash(request, "Runtime KYC and screen parameterization matrix published.", "success")
    return RedirectResponse(url="/admin/parameterization", status_code=303)


def _get_facility_report_rows(db: Session) -> list[dict[str, str]]:
    facilities = (
        db.query(CreditFacilityRequest)
        .options(joinedload(CreditFacilityRequest.created_by))
        .order_by(CreditFacilityRequest.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "Reference": f.reference_number,
            "Customer": f.customer_name,
            "Product": f.product_type,
            "Sector": f.business_sector,
            "Requested Amount": f"{settings.currency_code} {f.requested_amount:,.2f}",
            "Approved Amount": (
                f"{settings.currency_code} {f.approved_amount:,.2f}"
                if f.approved_amount
                else "—"
            ),
            "Status": f.status.value,
            "Created By": f.created_by.full_name if f.created_by else "System",
            "Created At": f.created_at.strftime("%Y-%m-%d"),
        }
        for f in facilities
    ]


@router.get("/reports")
def reports_page(
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    rows = _get_facility_report_rows(db)
    columns = list(rows[0].keys()) if rows else [
        "Reference",
        "Customer",
        "Product",
        "Sector",
        "Requested Amount",
        "Approved Amount",
        "Status",
        "Created At",
    ]
    return render(
        request,
        "reports/index.html",
        {
            "title": "Reports & Regulatory Exports",
            "section_name": "Regulatory & Reporting",
            "rows": rows,
            "columns": columns,
        },
        db=db,
        current_user=current_user,
    )


@router.get("/reports/export/{fmt}")
def export_reports_web(
    fmt: str,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    rows = _get_facility_report_rows(db)
    fmt_low = fmt.lower()
    if fmt_low == "csv":
        return Response(
            content=export_csv(rows),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="facility-report.csv"'},
        )
    if fmt_low == "excel":
        return Response(
            content=export_excel(rows),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="facility-report.xlsx"'},
        )
    return Response(
        content=export_pdf(rows),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="facility-report.pdf"'},
    )
