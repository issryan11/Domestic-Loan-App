from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.models import (
    AccountRoleType,
    AppRoles,
    ApprovalStatus,
    FundingDocument,
    LedgerEntry,
    PaymentSchedule,
    PaymentScheduleType,
    TransactionApprovalRequest,
    TransactionApprovalType,
    User,
    UserAccount,
)
from app.security import flash, require_roles, require_user
from app.services.accounting import (
    ensure_unique_reference,
    process_transaction_approval,
)
from app.templating import render

router = APIRouter(prefix="/accounting", tags=["Web Treasury & Accounting"])

ALLOWED_DOC_EXTS = {".pdf", ".doc", ".docx"}


def _parse_date(date_str: str) -> datetime:
    dt = datetime.strptime(date_str.strip(), "%Y-%m-%d")
    return dt.replace(tzinfo=timezone.utc)


@router.get("")
def accounts_overview(
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    accounts = (
        db.query(UserAccount)
        .options(joinedload(UserAccount.owner_user))
        .order_by(UserAccount.account_role_type.asc(), UserAccount.account_number.asc())
        .all()
    )
    cashier_liquidity = sum(
        (Decimal(str(a.current_balance)) for a in accounts if a.account_role_type == AccountRoleType.Cashier),
        Decimal("0.00"),
    )
    credit_exposure = sum(
        (
            abs(Decimal(str(a.current_balance)))
            for a in accounts
            if a.account_role_type in (AccountRoleType.Merchant, AccountRoleType.Debtor)
            and a.current_balance < 0
        ),
        Decimal("0.00"),
    )
    gl_balance = sum(
        (Decimal(str(a.current_balance)) for a in accounts if a.account_role_type == AccountRoleType.GeneralLedger),
        Decimal("0.00"),
    )
    return render(
        request,
        "accounting/accounts.html",
        {
            "title": "Accounts Overview",
            "section_name": "Treasury & Ledger",
            "accounts": accounts,
            "cashier_liquidity": cashier_liquidity,
            "credit_exposure": credit_exposure,
            "gl_balance": gl_balance,
        },
        db=db,
        current_user=current_user,
    )


@router.get("/funding")
def funding_form(
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    cashier_accounts = (
        db.query(UserAccount)
        .options(joinedload(UserAccount.owner_user))
        .filter(
            UserAccount.account_role_type == AccountRoleType.Cashier,
            UserAccount.owner_user_id.isnot(None),
        )
        .all()
    )
    merchant_accounts = (
        db.query(UserAccount)
        .options(joinedload(UserAccount.owner_user))
        .filter(
            UserAccount.account_role_type.in_([AccountRoleType.Merchant, AccountRoleType.Debtor]),
            UserAccount.owner_user_id.isnot(None),
        )
        .all()
    )
    return render(
        request,
        "accounting/funding.html",
        {
            "title": "Fund Merchant Facility",
            "section_name": "Treasury & Ledger",
            "cashier_accounts": cashier_accounts,
            "merchant_accounts": merchant_accounts,
            "schedule_types": [s.value for s in PaymentScheduleType],
        },
        db=db,
        current_user=current_user,
    )


@router.post("/funding")
async def funding_submit(
    request: Request,
    cashier_user_id: str = Form(...),
    merchant_user_id: str = Form(...),
    amount: Decimal = Form(...),
    reference_number: str = Form(...),
    narrative: str = Form(...),
    repayment_start_date: str = Form(...),
    repayment_end_date: str = Form(...),
    payment_schedule_type: str = Form(default="Monthly"),
    installment_count: int = Form(default=1),
    attachments: list[UploadFile] = File(default=[]),
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    start_dt = _parse_date(repayment_start_date)
    end_dt = _parse_date(repayment_end_date)
    if end_dt < start_dt:
        flash(request, "Repayment maturity date must be on or after the start date.", "danger")
        return RedirectResponse(url="/accounting/funding", status_code=303)

    if amount <= 0:
        flash(request, "Disbursement principal must be strictly positive.", "danger")
        return RedirectResponse(url="/accounting/funding", status_code=303)

    valid_files: list[tuple[UploadFile, bytes]] = []
    for up in attachments:
        if not up or not up.filename:
            continue
        ext = Path(up.filename).suffix.lower()
        if ext not in ALLOWED_DOC_EXTS:
            flash(request, "Only PDF, DOC, and DOCX files are permitted for collateral dossiers.", "danger")
            return RedirectResponse(url="/accounting/funding", status_code=303)
        content = await up.read()
        if content:
            valid_files.append((up, content))

    ref = ensure_unique_reference(db, reference_number)
    approval_req = TransactionApprovalRequest(
        approval_type=TransactionApprovalType.Create,
        status=ApprovalStatus.Pending,
        requested_by_user_id=current_user.id,
        requested_cashier_user_id=cashier_user_id,
        requested_beneficiary_user_id=merchant_user_id,
        requested_entry_type="Funding",
        requested_amount=amount,
        requested_narrative=narrative.strip() or "Funding request pending approval",
        requested_reference_number=ref,
        notes="Pending Checker/Approver sign-off for facility funding.",
    )
    schedule = PaymentSchedule(
        funding_reference_number=ref,
        cashier_user_id=cashier_user_id,
        merchant_user_id=merchant_user_id,
        repayment_start_date=start_dt,
        repayment_end_date=end_dt,
        schedule_type=PaymentScheduleType(payment_schedule_type),
        installment_count=max(1, installment_count),
        notes=narrative.strip() or "Funding schedule captured",
        is_active=True,
    )
    db.add_all([approval_req, schedule])
    db.flush()

    for up, content in valid_files:
        ext = Path(up.filename or ".pdf").suffix.lower()
        stored_name = f"{uuid.uuid4().hex}{ext}"
        dest = settings.upload_dir / stored_name
        dest.write_bytes(content)
        db.add(
            FundingDocument(
                funding_schedule_id=schedule.id,
                file_name=up.filename or stored_name,
                stored_file_name=stored_name,
                content_type=up.content_type or "application/octet-stream",
                file_size=len(content),
            )
        )

    db.commit()
    flash(
        request,
        f"Facility funding {ref} submitted to the Approval Queue and amortization schedule saved.",
        "success",
    )
    return RedirectResponse(url="/accounting", status_code=303)


@router.get("/repayment")
def repayment_form(
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    debtor_accounts = (
        db.query(UserAccount)
        .options(joinedload(UserAccount.owner_user))
        .filter(
            UserAccount.account_role_type.in_([AccountRoleType.Merchant, AccountRoleType.Debtor]),
            UserAccount.owner_user_id.isnot(None),
        )
        .all()
    )
    cashier_accounts = (
        db.query(UserAccount)
        .options(joinedload(UserAccount.owner_user))
        .filter(
            UserAccount.account_role_type == AccountRoleType.Cashier,
            UserAccount.owner_user_id.isnot(None),
        )
        .all()
    )
    return render(
        request,
        "accounting/repayment.html",
        {
            "title": "Record Debt Repayment",
            "section_name": "Treasury & Ledger",
            "debtor_accounts": debtor_accounts,
            "cashier_accounts": cashier_accounts,
        },
        db=db,
        current_user=current_user,
    )


@router.post("/repayment")
def repayment_submit(
    request: Request,
    debtor_user_id: str = Form(...),
    cashier_user_id: str = Form(...),
    amount: Decimal = Form(...),
    reference_number: str = Form(...),
    narrative: str = Form(...),
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    if amount <= 0:
        flash(request, "Repayment amount must be strictly positive.", "danger")
        return RedirectResponse(url="/accounting/repayment", status_code=303)

    ref = ensure_unique_reference(db, reference_number)
    req = TransactionApprovalRequest(
        approval_type=TransactionApprovalType.Create,
        status=ApprovalStatus.Pending,
        requested_by_user_id=current_user.id,
        requested_cashier_user_id=cashier_user_id,
        requested_beneficiary_user_id=debtor_user_id,
        requested_entry_type="Repayment",
        requested_amount=amount,
        requested_narrative=narrative.strip() or "Repayment receipt pending approval",
        requested_reference_number=ref,
        notes="Pending Checker/Approver sign-off for principal repayment.",
    )
    db.add(req)
    db.commit()
    flash(request, f"Repayment receipt {ref} submitted to the Approval Queue.", "success")
    return RedirectResponse(url="/accounting", status_code=303)


@router.get("/schedules")
def payment_schedules_list(
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    schedules = (
        db.query(PaymentSchedule)
        .options(
            joinedload(PaymentSchedule.cashier_user),
            joinedload(PaymentSchedule.merchant_user),
            joinedload(PaymentSchedule.documents),
        )
        .order_by(PaymentSchedule.created_at.desc())
        .all()
    )
    return render(
        request,
        "accounting/schedules.html",
        {
            "title": "Payment Schedules",
            "section_name": "Treasury & Ledger",
            "schedules": schedules,
            "schedule_types": [s.value for s in PaymentScheduleType],
        },
        db=db,
        current_user=current_user,
    )


@router.post("/schedules/{schedule_id}/update")
def update_schedule(
    schedule_id: int,
    request: Request,
    schedule_type: str = Form(...),
    repayment_start_date: str = Form(...),
    repayment_end_date: str = Form(...),
    installment_count: int = Form(default=1),
    notes: Optional[str] = Form(default=None),
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    sched = db.query(PaymentSchedule).filter(PaymentSchedule.id == schedule_id).first()
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    start_dt = _parse_date(repayment_start_date)
    end_dt = _parse_date(repayment_end_date)
    if end_dt < start_dt:
        flash(request, "Maturity date must be on or after the start date.", "danger")
        return RedirectResponse(url="/accounting/schedules", status_code=303)

    sched.schedule_type = PaymentScheduleType(schedule_type)
    sched.repayment_start_date = start_dt
    sched.repayment_end_date = end_dt
    sched.installment_count = max(1, installment_count)
    sched.notes = notes
    sched.updated_at = datetime.now(timezone.utc)
    db.commit()
    flash(request, f"Amortization schedule {sched.funding_reference_number} restructured.", "success")
    return RedirectResponse(url="/accounting/schedules", status_code=303)


@router.get("/ledger")
def general_ledger_journal(
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    entries = (
        db.query(LedgerEntry)
        .options(joinedload(LedgerEntry.account), joinedload(LedgerEntry.counter_account))
        .order_by(LedgerEntry.created_at.desc(), LedgerEntry.id.desc())
        .limit(200)
        .all()
    )
    return render(
        request,
        "accounting/ledger.html",
        {
            "title": "General Ledger",
            "section_name": "Treasury & Ledger",
            "entries": entries,
        },
        db=db,
        current_user=current_user,
    )


@router.get("/voucher/{entry_id}")
def voucher_details(
    entry_id: int,
    request: Request,
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    entry = (
        db.query(LedgerEntry)
        .options(
            joinedload(LedgerEntry.account).joinedload(UserAccount.owner_user),
            joinedload(LedgerEntry.counter_account).joinedload(UserAccount.owner_user),
            joinedload(LedgerEntry.created_by_user),
        )
        .filter(LedgerEntry.id == entry_id)
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Ledger voucher not found.")
    return render(
        request,
        "accounting/voucher.html",
        {
            "title": f"Voucher {entry.reference_number}",
            "section_name": "Treasury & Ledger",
            "entry": entry,
        },
        db=db,
        current_user=current_user,
    )


@router.post("/voucher/{entry_id}/edit")
def request_voucher_edit(
    entry_id: int,
    request: Request,
    amount: Decimal = Form(...),
    reference_number: str = Form(...),
    narrative: str = Form(...),
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    entry = (
        db.query(LedgerEntry)
        .options(joinedload(LedgerEntry.account), joinedload(LedgerEntry.counter_account))
        .filter(LedgerEntry.id == entry_id)
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Ledger entry not found.")

    req = TransactionApprovalRequest(
        ledger_entry_id=entry.id,
        approval_type=TransactionApprovalType.Edit,
        status=ApprovalStatus.Pending,
        requested_by_user_id=current_user.id,
        requested_cashier_user_id=entry.account.owner_user_id if entry.account else None,
        requested_beneficiary_user_id=(
            entry.counter_account.owner_user_id if entry.counter_account else None
        ),
        requested_entry_type="Amendment",
        requested_amount=amount,
        requested_narrative=narrative.strip() or entry.narrative,
        requested_reference_number=reference_number.strip() or entry.reference_number,
        notes="Pending Checker/Approver sign-off for voucher edit.",
    )
    db.add(req)
    db.commit()
    flash(request, "Voucher amendment submitted to the Transaction Approval Queue.", "success")
    return RedirectResponse(url=f"/accounting/voucher/{entry_id}", status_code=303)


@router.post("/voucher/{entry_id}/reverse")
def request_voucher_reversal(
    entry_id: int,
    request: Request,
    notes: Optional[str] = Form(default=None),
    current_user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    entry = (
        db.query(LedgerEntry)
        .options(joinedload(LedgerEntry.account), joinedload(LedgerEntry.counter_account))
        .filter(LedgerEntry.id == entry_id)
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Ledger entry not found.")

    req = TransactionApprovalRequest(
        ledger_entry_id=entry.id,
        approval_type=TransactionApprovalType.Reverse,
        status=ApprovalStatus.Pending,
        requested_by_user_id=current_user.id,
        requested_cashier_user_id=entry.account.owner_user_id if entry.account else None,
        requested_beneficiary_user_id=(
            entry.counter_account.owner_user_id if entry.counter_account else None
        ),
        requested_entry_type="Reversal",
        requested_amount=entry.amount,
        requested_narrative=f"Contra-reversal requested for {entry.reference_number}",
        requested_reference_number=f"{entry.reference_number}-REV",
        notes=(notes.strip() if notes and notes.strip() else "Pending approval for contra-entry reversal."),
    )
    db.add(req)
    db.commit()
    flash(request, "Contra-entry reversal submitted to the Transaction Approval Queue.", "success")
    return RedirectResponse(url=f"/accounting/voucher/{entry_id}", status_code=303)


@router.get("/approvals")
def transaction_approvals_queue(
    request: Request,
    current_user: User = Depends(
        require_roles(AppRoles.ADMIN, AppRoles.APPROVER, AppRoles.CHECKER, AppRoles.BRANCH_MANAGER)
    ),
    db: Session = Depends(get_db),
):
    pending = (
        db.query(TransactionApprovalRequest)
        .options(
            joinedload(TransactionApprovalRequest.ledger_entry),
            joinedload(TransactionApprovalRequest.requested_by_user),
        )
        .filter(TransactionApprovalRequest.status == ApprovalStatus.Pending)
        .order_by(TransactionApprovalRequest.created_at.desc())
        .all()
    )
    return render(
        request,
        "accounting/approvals.html",
        {
            "title": "Transaction Approvals",
            "section_name": "Treasury & Ledger",
            "pending": pending,
        },
        db=db,
        current_user=current_user,
    )


@router.post("/approvals/{request_id}/decide")
def decide_transaction_web(
    request_id: int,
    request: Request,
    approved: str = Form(default="true"),
    notes: Optional[str] = Form(default=None),
    current_user: User = Depends(
        require_roles(AppRoles.ADMIN, AppRoles.APPROVER, AppRoles.CHECKER, AppRoles.BRANCH_MANAGER)
    ),
    db: Session = Depends(get_db),
):
    is_approved = approved.lower() == "true"
    try:
        process_transaction_approval(db, request_id, current_user, is_approved, notes)
        db.commit()
        flash(
            request,
            "Transaction request authorized and posted to General Ledger."
            if is_approved
            else "Transaction request rejected and returned to maker.",
            "success",
        )
    except ValueError as exc:
        db.rollback()
        flash(request, str(exc), "danger")
    return RedirectResponse(url="/accounting/approvals", status_code=303)
