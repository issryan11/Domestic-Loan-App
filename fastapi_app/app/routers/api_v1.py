from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.models import (
    AccountRoleType,
    AppRoles,
    ApprovalStatus,
    CreditFacilityRequest,
    CreditRequestStatus,
    KycFieldConfiguration,
    LedgerEntry,
    PaymentSchedule,
    ProfileApprovalRequest,
    TransactionApprovalRequest,
    TransactionApprovalType,
    User,
    UserAccount,
)
from app.schemas import (
    AccountOut,
    ApprovalDecisionIn,
    DashboardMetricsOut,
    FacilityDecisionIn,
    FacilityOut,
    FacilityRequestIn,
    FundingRequestIn,
    GlAccountIn,
    KycFieldUpdateIn,
    LedgerEntryOut,
    LoginRequest,
    ProfileApprovalIn,
    RepaymentRequestIn,
    TokenResponse,
    TransactionApprovalOut,
    UserOut,
)
from app.security import (
    create_access_token,
    require_roles,
    require_user,
    verify_password,
)
from app.services.accounting import (
    ensure_unique_reference,
    log_audit,
    process_transaction_approval,
)
from app.services.exports import export_csv, export_excel, export_pdf
from app.services.profiles import process_profile_approval

router = APIRouter(prefix="/api/v1", tags=["TCS Sovereign REST API v1"])


@router.post("/auth/token", response_model=TokenResponse, summary="Obtain JWT Bearer Token")
def login_for_access_token(payload: LoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .filter(func.lower(User.email) == payload.email.lower().strip(), User.is_active.is_(True))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid institutional email or password.",
        )
    token = create_access_token(user.id, user.email)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user_email=user.email,
        roles=user.role_names,
    )


@router.get("/auth/me", response_model=UserOut, summary="Inspect Authenticated Operator")
def get_me(user: User = Depends(require_user)):
    return UserOut(
        id=user.id,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        phone_number=user.phone_number,
        national_id=user.national_id,
        branch_code=user.branch_code,
        department=user.department,
        designation=user.designation,
        user_type=user.user_type,
        account_role_type=user.account_role_type,
        is_active=user.is_active,
        is_kyc_complete=user.is_kyc_complete,
        roles=user.role_names,
        created_at=user.created_at,
    )


@router.get("/dashboard", response_model=DashboardMetricsOut, summary="Executive Telemetry Snapshot")
def get_dashboard_metrics(
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    total_users = db.query(User).count()
    active_users = db.query(User).filter(User.is_active.is_(True)).count()
    total_merchants = (
        db.query(User).filter(User.account_role_type == AppRoles.MERCHANT).count()
    )
    total_debtors = (
        db.query(User)
        .filter(User.account_role_type.in_([AppRoles.MERCHANT, AppRoles.DEBTOR]))
        .count()
    )
    total_cashiers = (
        db.query(User).filter(User.account_role_type == AppRoles.CASHIER).count()
    )
    portal_balance = (
        db.query(func.coalesce(func.sum(UserAccount.current_balance), 0))
        .filter(UserAccount.account_role_type == AccountRoleType.Cashier)
        .scalar()
    )
    disbursed = (
        db.query(func.coalesce(func.sum(LedgerEntry.amount), 0))
        .filter(LedgerEntry.entry_type == "MERCHANT_PRINCIPAL_DEBIT")
        .scalar()
    )
    repaid = (
        db.query(func.coalesce(func.sum(LedgerEntry.amount), 0))
        .filter(LedgerEntry.entry_type == "DEBT_REPAYMENT_CREDIT")
        .scalar()
    )
    missed = db.query(func.coalesce(func.sum(UserAccount.missed_payments_count), 0)).scalar()
    penalty = db.query(func.coalesce(func.sum(UserAccount.penalty_amount), 0)).scalar()
    fac_count = db.query(CreditFacilityRequest).count()
    tx_pending = (
        db.query(TransactionApprovalRequest)
        .filter(TransactionApprovalRequest.status == ApprovalStatus.Pending)
        .count()
    )
    prof_pending = (
        db.query(ProfileApprovalRequest)
        .filter(ProfileApprovalRequest.status == ApprovalStatus.Pending)
        .count()
    )

    disb_dec = Decimal(str(disbursed or 0))
    rep_dec = Decimal(str(repaid or 0))

    return DashboardMetricsOut(
        current_user_name=user.full_name,
        current_user_role=(user.role_names[0] if user.role_names else user.account_role_type or "Operator"),
        total_users=total_users,
        active_users=active_users,
        total_merchants=total_merchants,
        total_debtors=total_debtors,
        total_cashiers=total_cashiers,
        total_portal_balance=Decimal(str(portal_balance or 0)),
        total_disbursed=disb_dec,
        total_repaid=rep_dec,
        total_outstanding=max(Decimal("0.00"), disb_dec - rep_dec),
        total_missed_payments=int(missed or 0),
        total_penalty=Decimal(str(penalty or 0)),
        facility_requests_count=fac_count,
        pending_tx_approvals=tx_pending,
        pending_profile_approvals=prof_pending,
    )


@router.get("/accounts", response_model=list[AccountOut], summary="List Sub-Ledger & GL Accounts")
def list_accounts(user: User = Depends(require_user), db: Session = Depends(get_db)):
    accounts = (
        db.query(UserAccount)
        .options(joinedload(UserAccount.owner_user))
        .order_by(UserAccount.account_role_type.asc(), UserAccount.account_number.asc())
        .all()
    )
    return [
        AccountOut(
            id=a.id,
            account_number=a.account_number,
            account_name=a.account_name,
            account_role_type=a.account_role_type,
            current_balance=a.current_balance,
            funding_amount=a.funding_amount,
            penalty_amount=a.penalty_amount,
            missed_payments_count=a.missed_payments_count,
            owner_user_id=a.owner_user_id,
            owner_name=a.owner_user.full_name if a.owner_user else "System Control",
            is_active=a.is_active,
            created_at=a.created_at,
        )
        for a in accounts
    ]


@router.get("/ledger", response_model=list[LedgerEntryOut], summary="List Double-Entry Journal")
def list_ledger(
    limit: int = Query(default=200, ge=1, le=500),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    entries = (
        db.query(LedgerEntry)
        .options(joinedload(LedgerEntry.account), joinedload(LedgerEntry.counter_account))
        .order_by(LedgerEntry.created_at.desc(), LedgerEntry.id.desc())
        .limit(limit)
        .all()
    )
    return [
        LedgerEntryOut(
            id=e.id,
            account_id=e.account_id,
            account_name=e.account.account_name if e.account else "Unknown",
            counter_account_id=e.counter_account_id,
            counter_account_name=e.counter_account.account_name if e.counter_account else None,
            entry_type=e.entry_type,
            amount=e.amount,
            running_balance=e.running_balance,
            narrative=e.narrative,
            reference_number=e.reference_number,
            created_at=e.created_at,
        )
        for e in entries
    ]


@router.post(
    "/transactions/funding",
    response_model=TransactionApprovalOut,
    status_code=status.HTTP_201_CREATED,
    summary="Submit Maker-Checker Facility Funding Request",
)
def submit_funding_api(
    payload: FundingRequestIn,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    if payload.repayment_end_date < payload.repayment_start_date:
        raise HTTPException(status_code=400, detail="Repayment end date must follow start date.")

    ref = ensure_unique_reference(db, payload.reference_number)
    req = TransactionApprovalRequest(
        approval_type=TransactionApprovalType.Create,
        status=ApprovalStatus.Pending,
        requested_by_user_id=user.id,
        requested_cashier_user_id=payload.cashier_user_id,
        requested_beneficiary_user_id=payload.merchant_user_id,
        requested_entry_type="Funding",
        requested_amount=payload.amount,
        requested_narrative=payload.narrative,
        requested_reference_number=ref,
        notes="Submitted via REST API v1 — awaiting Checker/Approver sign-off.",
    )
    schedule = PaymentSchedule(
        funding_reference_number=ref,
        cashier_user_id=payload.cashier_user_id,
        merchant_user_id=payload.merchant_user_id,
        repayment_start_date=payload.repayment_start_date,
        repayment_end_date=payload.repayment_end_date,
        schedule_type=payload.schedule_type,
        installment_count=payload.installment_count,
        notes=payload.narrative,
        is_active=True,
    )
    db.add_all([req, schedule])
    db.commit()
    db.refresh(req)
    return req


@router.post(
    "/transactions/repayments",
    response_model=TransactionApprovalOut,
    status_code=status.HTTP_201_CREATED,
    summary="Submit Maker-Checker Debt Repayment Request",
)
def submit_repayment_api(
    payload: RepaymentRequestIn,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    ref = ensure_unique_reference(db, payload.reference_number)
    req = TransactionApprovalRequest(
        approval_type=TransactionApprovalType.Create,
        status=ApprovalStatus.Pending,
        requested_by_user_id=user.id,
        requested_cashier_user_id=payload.cashier_user_id,
        requested_beneficiary_user_id=payload.debtor_user_id,
        requested_entry_type="Repayment",
        requested_amount=payload.amount,
        requested_narrative=payload.narrative,
        requested_reference_number=ref,
        notes="Submitted via REST API v1 — awaiting Checker/Approver sign-off.",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


@router.get(
    "/approvals/transactions",
    response_model=list[TransactionApprovalOut],
    summary="List Pending Transaction Approvals",
)
def list_pending_transactions(
    user: User = Depends(
        require_roles(AppRoles.ADMIN, AppRoles.APPROVER, AppRoles.CHECKER, AppRoles.BRANCH_MANAGER)
    ),
    db: Session = Depends(get_db),
):
    return (
        db.query(TransactionApprovalRequest)
        .filter(TransactionApprovalRequest.status == ApprovalStatus.Pending)
        .order_by(TransactionApprovalRequest.created_at.desc())
        .all()
    )


@router.post(
    "/approvals/transactions/{request_id}/decide",
    response_model=TransactionApprovalOut,
    summary="Authorize or Reject Pending Transaction",
)
def decide_transaction_api(
    request_id: int,
    payload: ApprovalDecisionIn,
    user: User = Depends(
        require_roles(AppRoles.ADMIN, AppRoles.APPROVER, AppRoles.CHECKER, AppRoles.BRANCH_MANAGER)
    ),
    db: Session = Depends(get_db),
):
    try:
        req = process_transaction_approval(
            db, request_id, user, payload.approved, payload.notes
        )
        db.commit()
        db.refresh(req)
        return req
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/facilities", response_model=list[FacilityOut], summary="List Credit Facility Requests")
def list_facilities_api(user: User = Depends(require_user), db: Session = Depends(get_db)):
    return (
        db.query(CreditFacilityRequest)
        .order_by(CreditFacilityRequest.created_at.desc())
        .all()
    )


@router.post(
    "/facilities",
    response_model=FacilityOut,
    status_code=status.HTTP_201_CREATED,
    summary="Originate Credit Facility Application",
)
def create_facility_api(
    payload: FacilityRequestIn,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    count = db.query(CreditFacilityRequest).count() + 45
    ref = f"CFR-{datetime.now(timezone.utc).year}-{count:04d}"
    fac = CreditFacilityRequest(
        reference_number=ref,
        customer_name=payload.customer_name.strip(),
        product_type=payload.product_type.strip(),
        credit_type=payload.credit_type,
        business_sector=payload.business_sector.strip(),
        requested_amount=payload.requested_amount,
        purpose=payload.purpose.strip(),
        guarantor_name=payload.guarantor_name,
        guarantor_phone=payload.guarantor_phone,
        business_address=payload.business_address,
        status=CreditRequestStatus.Submitted,
        created_by_id=user.id,
    )
    db.add(fac)
    log_audit(
        db,
        action="FacilityOriginated",
        entity_type="CreditFacilityRequest",
        entity_id=ref,
        description=f"Originated facility request {ref} for {fac.customer_name} ({fac.requested_amount:,.2f}).",
        performed_by_user_id=user.id,
    )
    db.commit()
    db.refresh(fac)
    return fac


@router.post(
    "/facilities/{facility_id}/decide",
    response_model=FacilityOut,
    summary="Advance, Approve, or Reject Credit Facility",
)
def decide_facility_api(
    facility_id: int,
    payload: FacilityDecisionIn,
    user: User = Depends(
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
        raise HTTPException(status_code=404, detail="Facility request not found.")
    fac.status = payload.status
    if payload.status == CreditRequestStatus.Approved:
        fac.approved_amount = payload.approved_amount or fac.requested_amount
    fac.review_notes = payload.review_notes
    fac.reviewed_by_id = user.id
    fac.reviewed_at = datetime.now(timezone.utc)
    log_audit(
        db,
        action=f"Facility{payload.status.value}",
        entity_type="CreditFacilityRequest",
        entity_id=fac.reference_number,
        description=f"Updated facility {fac.reference_number} status to {payload.status.value}.",
        performed_by_user_id=user.id,
        notes=payload.review_notes,
    )
    db.commit()
    db.refresh(fac)
    return fac


@router.get("/profiles", response_model=list[UserOut], summary="List Institutional & Client Profiles")
def list_profiles_api(user: User = Depends(require_user), db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.last_name.asc(), User.first_name.asc()).all()
    return [
        UserOut(
            id=u.id,
            email=u.email,
            first_name=u.first_name,
            last_name=u.last_name,
            phone_number=u.phone_number,
            national_id=u.national_id,
            branch_code=u.branch_code,
            department=u.department,
            designation=u.designation,
            user_type=u.user_type,
            account_role_type=u.account_role_type,
            is_active=u.is_active,
            is_kyc_complete=u.is_kyc_complete,
            roles=u.role_names,
            created_at=u.created_at,
        )
        for u in users
    ]


@router.post("/profiles/requests", status_code=status.HTTP_201_CREATED, summary="Submit Profile Maker Request")
def submit_profile_request_api(
    payload: ProfileApprovalIn,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    req = ProfileApprovalRequest(
        request_type=payload.request_type,
        status=ApprovalStatus.Pending,
        target_user_id=payload.target_user_id,
        requested_by_user_id=user.id,
        first_name=payload.first_name,
        last_name=payload.last_name,
        email=str(payload.email),
        phone_number=payload.phone_number,
        national_id=payload.national_id,
        branch_code=payload.branch_code,
        department=payload.department,
        designation=payload.designation,
        user_type=payload.user_type,
        account_role_type=payload.account_role_type,
        requested_roles=payload.requested_roles,
        city=payload.city,
        country=payload.country,
        address=payload.address,
        notes=payload.notes,
    )
    db.add(req)
    db.flush()
    log_audit(
        db,
        action="ProfileRequestSubmitted",
        entity_type="ProfileApprovalRequest",
        entity_id=str(req.id),
        description=f"Submitted {req.request_type.value} request for {req.first_name} {req.last_name}.",
        performed_by_user_id=user.id,
        notes=req.notes,
    )
    db.commit()
    return {"id": req.id, "status": req.status.value}


@router.post("/approvals/profiles/{request_id}/decide", summary="Approve or Reject Profile Request")
def decide_profile_api(
    request_id: int,
    payload: ApprovalDecisionIn,
    user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    try:
        req = process_profile_approval(db, request_id, user, payload.approved, payload.notes)
        db.commit()
        return {"id": req.id, "status": req.status.value}
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/admin/gl-accounts", response_model=list[AccountOut], summary="List GL Control Accounts")
def list_gl_accounts_api(
    user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    accounts = (
        db.query(UserAccount)
        .filter(UserAccount.account_role_type == AccountRoleType.GeneralLedger)
        .order_by(UserAccount.account_number.asc())
        .all()
    )
    return [
        AccountOut(
            id=a.id,
            account_number=a.account_number,
            account_name=a.account_name,
            account_role_type=a.account_role_type,
            current_balance=a.current_balance,
            funding_amount=a.funding_amount,
            penalty_amount=a.penalty_amount,
            missed_payments_count=a.missed_payments_count,
            is_active=a.is_active,
            created_at=a.created_at,
        )
        for a in accounts
    ]


@router.post("/admin/gl-accounts", response_model=AccountOut, status_code=201, summary="Create GL Control Account")
def create_gl_account_api(
    payload: GlAccountIn,
    user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    acct = UserAccount(
        account_number=payload.account_number.strip().upper(),
        account_name=payload.account_name.strip(),
        account_role_type=AccountRoleType.GeneralLedger,
        current_balance=Decimal("0.00"),
        is_active=payload.is_active,
    )
    db.add(acct)
    db.commit()
    db.refresh(acct)
    return AccountOut(
        id=acct.id,
        account_number=acct.account_number,
        account_name=acct.account_name,
        account_role_type=acct.account_role_type,
        current_balance=acct.current_balance,
        funding_amount=acct.funding_amount,
        penalty_amount=acct.penalty_amount,
        missed_payments_count=acct.missed_payments_count,
        is_active=acct.is_active,
        created_at=acct.created_at,
    )


@router.get("/admin/parameterization", summary="Get Runtime KYC Parameterization Matrix")
def get_parameterization_api(
    user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    fields = (
        db.query(KycFieldConfiguration)
        .order_by(KycFieldConfiguration.section.asc(), KycFieldConfiguration.label.asc())
        .all()
    )
    return [
        {
            "id": f.id,
            "field_name": f.field_name,
            "label": f.label,
            "section": f.section,
            "data_type": f.data_type,
            "role_name": f.role_name,
            "view_type": f.view_type.value,
            "is_required": f.is_required,
            "is_enabled": f.is_enabled,
        }
        for f in fields
    ]


@router.put("/admin/parameterization", summary="Update KYC Parameterization Matrix")
def update_parameterization_api(
    updates: list[KycFieldUpdateIn],
    user: User = Depends(require_roles(AppRoles.ADMIN)),
    db: Session = Depends(get_db),
):
    for item in updates:
        f = db.query(KycFieldConfiguration).filter(KycFieldConfiguration.id == item.id).first()
        if f:
            f.role_name = item.role_name
            f.view_type = item.view_type
            f.is_required = item.is_required
            f.is_enabled = item.is_enabled
    db.commit()
    return {"updated": len(updates)}


@router.get("/reports/export", summary="Download Regulatory Facility Report (CSV, Excel, PDF)")
def export_facility_report_api(
    format: str = Query(default="csv", pattern="^(csv|excel|pdf)$"),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    facilities = (
        db.query(CreditFacilityRequest)
        .options(joinedload(CreditFacilityRequest.created_by))
        .order_by(CreditFacilityRequest.created_at.desc())
        .limit(100)
        .all()
    )
    rows = [
        {
            "Reference": f.reference_number,
            "Customer": f.customer_name,
            "Product": f.product_type,
            "Credit Type": f.credit_type.value,
            "Sector": f.business_sector,
            "Requested Amount": f"{settings.currency_code} {f.requested_amount:,.2f}",
            "Approved Amount": f"{settings.currency_code} {f.approved_amount:,.2f}" if f.approved_amount else "—",
            "Status": f.status.value,
            "Created By": f.created_by.full_name if f.created_by else "System",
            "Created At": f.created_at.strftime("%Y-%m-%d"),
        }
        for f in facilities
    ]

    if format == "csv":
        return Response(
            content=export_csv(rows),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="tcs-facility-report.csv"'},
        )
    if format == "excel":
        return Response(
            content=export_excel(rows),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="tcs-facility-report.xlsx"'},
        )
    return Response(
        content=export_pdf(rows),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="tcs-facility-report.pdf"'},
    )
