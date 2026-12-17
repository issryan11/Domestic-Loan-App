from __future__ import annotations

import random
import string
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.models import (
    AccountRoleType,
    AppRoles,
    ApprovalStatus,
    AuditTrailEntry,
    LedgerEntry,
    TransactionApprovalRequest,
    TransactionApprovalType,
    User,
    UserAccount,
)

REF_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def log_audit(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str],
    description: str,
    performed_by_user_id: Optional[str] = None,
    target_user_id: Optional[str] = None,
    notes: Optional[str] = None,
) -> AuditTrailEntry:
    entry = AuditTrailEntry(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        description=description,
        notes=notes,
        performed_by_user_id=performed_by_user_id,
        target_user_id=target_user_id,
    )
    db.add(entry)
    return entry


def ensure_unique_reference(db: Session, candidate: Optional[str] = None) -> str:
    if candidate and candidate.strip():
        normalized = candidate.strip().upper()
        exists_entry = (
            db.query(LedgerEntry).filter(LedgerEntry.reference_number == normalized).first()
        )
        if not exists_entry:
            return normalized

    while True:
        generated = "TCS-" + "".join(random.choices(REF_ALPHABET, k=8))
        exists = db.query(LedgerEntry).filter(LedgerEntry.reference_number == generated).first()
        if not exists:
            return generated


def ensure_user_account(
    db: Session,
    user: User,
    role_type: AccountRoleType,
    initial_balance: Decimal = Decimal("0.00"),
) -> UserAccount:
    account = (
        db.query(UserAccount)
        .filter(
            UserAccount.owner_user_id == user.id,
            UserAccount.account_role_type == role_type,
        )
        .first()
    )
    if account:
        if not user.account_role_type:
            user.account_role_type = role_type.value
        return account

    prefix = role_type.value[:3].upper()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    while True:
        acct_no = f"{prefix}-{stamp}-{random.randint(1000, 9999)}"
        if not db.query(UserAccount).filter(UserAccount.account_number == acct_no).first():
            break

    account = UserAccount(
        account_number=acct_no,
        account_name=f"{user.full_name} ({role_type.value})",
        account_role_type=role_type,
        current_balance=initial_balance,
        owner_user_id=user.id,
        is_active=True,
    )
    user.account_role_type = role_type.value
    db.add(account)
    db.flush()
    return account


def get_general_ledger_account(db: Session) -> UserAccount:
    account = (
        db.query(UserAccount)
        .filter(
            UserAccount.account_role_type == AccountRoleType.GeneralLedger,
            UserAccount.is_active.is_(True),
        )
        .order_by(UserAccount.id.asc())
        .first()
    )
    if account:
        return account

    account = UserAccount(
        account_number="GL-1000",
        account_name="General Ledger Control",
        account_role_type=AccountRoleType.GeneralLedger,
        current_balance=Decimal("0.00"),
        is_active=True,
    )
    db.add(account)
    db.flush()
    return account


def _add_ledger_entry(
    db: Session,
    account: UserAccount,
    counter_account: Optional[UserAccount],
    entry_type: str,
    amount: Decimal,
    reference_number: str,
    narrative: str,
    created_by_user_id: Optional[str],
) -> LedgerEntry:
    entry = LedgerEntry(
        account_id=account.id,
        counter_account_id=counter_account.id if counter_account else None,
        entry_type=entry_type,
        amount=amount,
        running_balance=account.current_balance,
        narrative=narrative,
        reference_number=reference_number,
        created_by_user_id=created_by_user_id,
    )
    db.add(entry)
    db.flush()
    return entry


def fund_merchant_account(
    db: Session,
    cashier_user_id: str,
    merchant_user_id: str,
    amount: Decimal,
    reference_number: Optional[str],
    narrative: str,
    actor_user_id: Optional[str] = None,
) -> UserAccount:
    amount = Decimal(str(amount)).quantize(Decimal("0.01"))
    if amount <= 0:
        raise ValueError("Funding principal amount must be strictly positive.")

    cashier = db.query(User).filter(User.id == cashier_user_id).first()
    if not cashier:
        raise ValueError("Selected disbursing Cashier operator was not found.")

    merchant = db.query(User).filter(User.id == merchant_user_id).first()
    if not merchant:
        raise ValueError("Selected beneficiary Merchant/Debtor profile was not found.")

    cashier_account = (
        db.query(UserAccount)
        .filter(
            UserAccount.owner_user_id == cashier_user_id,
            UserAccount.account_role_type == AccountRoleType.Cashier,
        )
        .first()
        or ensure_user_account(db, cashier, AccountRoleType.Cashier)
    )

    merchant_account = (
        db.query(UserAccount)
        .filter(
            UserAccount.owner_user_id == merchant_user_id,
            UserAccount.account_role_type.in_([AccountRoleType.Merchant, AccountRoleType.Debtor]),
        )
        .first()
        or ensure_user_account(db, merchant, AccountRoleType.Merchant)
    )

    general_ledger = get_general_ledger_account(db)
    if Decimal(str(cashier_account.current_balance)) < amount:
        raise ValueError(
            "Cashier vault liquidity is insufficient to disburse the requested facility amount."
        )

    normalized_ref = ensure_unique_reference(db, reference_number)

    cashier_account.current_balance = Decimal(str(cashier_account.current_balance)) - amount
    merchant_account.current_balance = Decimal(str(merchant_account.current_balance)) - amount
    merchant_account.funding_amount = Decimal(str(merchant_account.funding_amount)) + amount
    general_ledger.current_balance = Decimal(str(general_ledger.current_balance)) + amount

    creator_id = actor_user_id or cashier_user_id
    _add_ledger_entry(
        db,
        cashier_account,
        general_ledger,
        "CASHIER_FUNDING_DEBIT",
        amount,
        normalized_ref,
        narrative,
        creator_id,
    )
    _add_ledger_entry(
        db,
        merchant_account,
        cashier_account,
        "MERCHANT_PRINCIPAL_DEBIT",
        amount,
        normalized_ref,
        f"Facility disbursement: {narrative}",
        merchant_user_id,
    )
    _add_ledger_entry(
        db,
        general_ledger,
        merchant_account,
        "GENERAL_LEDGER_PRINCIPAL_CREDIT",
        amount,
        normalized_ref,
        f"Principal funding posted for {merchant.full_name}",
        creator_id,
    )

    return merchant_account


def record_debt_repayment(
    db: Session,
    debtor_user_id: str,
    cashier_user_id: str,
    amount: Decimal,
    reference_number: Optional[str],
    narrative: str,
    actor_user_id: Optional[str] = None,
) -> UserAccount:
    amount = Decimal(str(amount)).quantize(Decimal("0.01"))
    if amount <= 0:
        raise ValueError("Repayment amount must be strictly positive.")

    debtor = db.query(User).filter(User.id == debtor_user_id).first()
    if not debtor:
        raise ValueError("Debtor or Merchant counterparty was not found.")

    cashier = db.query(User).filter(User.id == cashier_user_id).first()
    if not cashier:
        raise ValueError("Receiving Cashier operator was not found.")

    debtor_account = (
        db.query(UserAccount)
        .filter(
            UserAccount.owner_user_id == debtor_user_id,
            UserAccount.account_role_type.in_([AccountRoleType.Merchant, AccountRoleType.Debtor]),
        )
        .first()
        or ensure_user_account(db, debtor, AccountRoleType.Merchant)
    )
    cashier_account = (
        db.query(UserAccount)
        .filter(
            UserAccount.owner_user_id == cashier_user_id,
            UserAccount.account_role_type == AccountRoleType.Cashier,
        )
        .first()
        or ensure_user_account(db, cashier, AccountRoleType.Cashier)
    )
    general_ledger = get_general_ledger_account(db)

    debtor_balance = Decimal(str(debtor_account.current_balance))
    if debtor_balance >= 0:
        raise ValueError("The selected account has no outstanding credit balance to settle.")

    if amount > abs(debtor_balance):
        raise ValueError("Repayment exceeds the outstanding principal balance on this facility.")

    normalized_ref = ensure_unique_reference(db, reference_number)

    debtor_account.current_balance = debtor_balance + amount
    debtor_account.funding_amount = max(
        Decimal("0.00"), Decimal(str(debtor_account.funding_amount)) - amount
    )
    general_ledger.current_balance = Decimal(str(general_ledger.current_balance)) - amount
    cashier_account.current_balance = Decimal(str(cashier_account.current_balance)) + amount

    creator_id = actor_user_id or cashier_user_id
    _add_ledger_entry(
        db,
        debtor_account,
        general_ledger,
        "DEBT_REPAYMENT_CREDIT",
        amount,
        normalized_ref,
        narrative,
        debtor_user_id,
    )
    _add_ledger_entry(
        db,
        general_ledger,
        cashier_account,
        "GENERAL_LEDGER_SETTLEMENT_DEBIT",
        amount,
        normalized_ref,
        f"Principal settlement received from {debtor.full_name}",
        creator_id,
    )
    _add_ledger_entry(
        db,
        cashier_account,
        debtor_account,
        "CASHIER_REPAYMENT_TOPUP",
        amount,
        normalized_ref,
        f"Repayment collection from {debtor.full_name}",
        creator_id,
    )

    return debtor_account


def process_transaction_approval(
    db: Session,
    request_id: int,
    reviewer: User,
    approved: bool,
    notes: Optional[str] = None,
) -> TransactionApprovalRequest:
    req = (
        db.query(TransactionApprovalRequest)
        .options(
            joinedload(TransactionApprovalRequest.ledger_entry).joinedload(LedgerEntry.account)
        )
        .filter(TransactionApprovalRequest.id == request_id)
        .first()
    )
    if not req:
        raise ValueError("Transaction approval request was not found.")

    if req.status != ApprovalStatus.Pending:
        raise ValueError("This transaction approval request has already been processed.")

    if not approved and (not notes or not notes.strip()):
        raise ValueError("A mandatory audit rejection reason is required when returning a request.")

    # Enforce Maker-Checker separation for non-Admin operators
    if (
        req.requested_by_user_id
        and req.requested_by_user_id == reviewer.id
        and not reviewer.has_any_role(AppRoles.ADMIN)
    ):
        raise ValueError(
            "Segregation of duties violation: makers cannot self-authorize their own requests."
        )

    req.reviewed_by_user_id = reviewer.id
    req.reviewed_at = datetime.now(timezone.utc)
    req.status = ApprovalStatus.Approved if approved else ApprovalStatus.Rejected
    if notes and notes.strip():
        req.notes = notes.strip()

    if approved:
        if req.approval_type == TransactionApprovalType.Create:
            if (
                req.requested_entry_type.lower() == "funding"
                and req.requested_cashier_user_id
                and req.requested_beneficiary_user_id
            ):
                fund_merchant_account(
                    db,
                    req.requested_cashier_user_id,
                    req.requested_beneficiary_user_id,
                    Decimal(str(req.requested_amount)),
                    req.requested_reference_number,
                    req.requested_narrative,
                    actor_user_id=req.requested_by_user_id or reviewer.id,
                )
            elif (
                req.requested_entry_type.lower() == "repayment"
                and req.requested_cashier_user_id
                and req.requested_beneficiary_user_id
            ):
                record_debt_repayment(
                    db,
                    req.requested_beneficiary_user_id,
                    req.requested_cashier_user_id,
                    Decimal(str(req.requested_amount)),
                    req.requested_reference_number,
                    req.requested_narrative,
                    actor_user_id=req.requested_by_user_id or reviewer.id,
                )

            created_entry = (
                db.query(LedgerEntry)
                .filter(LedgerEntry.reference_number == req.requested_reference_number)
                .order_by(LedgerEntry.id.asc())
                .first()
            )
            if created_entry:
                req.ledger_entry_id = created_entry.id

        elif req.approval_type == TransactionApprovalType.Edit:
            entry = req.ledger_entry
            if not entry:
                raise ValueError("Target ledger entry could not be located for amendment.")
            old_amount = Decimal(str(entry.amount))
            new_amount = Decimal(str(req.requested_amount))
            delta = new_amount - old_amount
            is_debit = "DEBIT" in entry.entry_type.upper()

            if entry.account and delta != 0:
                entry.account.current_balance = Decimal(str(entry.account.current_balance)) + (
                    -delta if is_debit else delta
                )
                entry.running_balance = entry.account.current_balance

            entry.amount = new_amount
            entry.narrative = req.requested_narrative
            entry.reference_number = req.requested_reference_number

        elif req.approval_type == TransactionApprovalType.Reverse:
            entry = req.ledger_entry
            if not entry:
                raise ValueError("Target ledger entry could not be located for reversal.")

            related_entries = (
                db.query(LedgerEntry)
                .options(joinedload(LedgerEntry.account))
                .filter(LedgerEntry.reference_number == entry.reference_number)
                .all()
            ) or [entry]

            rev_ref = ensure_unique_reference(db, f"{entry.reference_number}-REV")
            for rel in related_entries:
                is_debit = "DEBIT" in rel.entry_type.upper()
                amt = Decimal(str(rel.amount))
                if rel.account:
                    rel.account.current_balance = Decimal(str(rel.account.current_balance)) + (
                        amt if is_debit else -amt
                    )
                rev_entry = LedgerEntry(
                    account_id=rel.account_id,
                    counter_account_id=rel.counter_account_id,
                    entry_type="REVERSAL_CREDIT" if is_debit else "REVERSAL_DEBIT",
                    amount=amt,
                    running_balance=rel.account.current_balance if rel.account else Decimal("0.00"),
                    narrative=f"Authorized contra-reversal for {rel.reference_number}",
                    reference_number=rev_ref,
                    created_by_user_id=reviewer.id,
                )
                db.add(rev_entry)

    log_audit(
        db,
        action="TransactionApproved" if approved else "TransactionRejected",
        entity_type="TransactionApprovalRequest",
        entity_id=str(req.id),
        description=(
            f"{'Authorized' if approved else 'Rejected'} {req.approval_type.value} transaction "
            f"request ({req.requested_reference_number}) for {req.requested_amount:,.2f}."
        ),
        performed_by_user_id=reviewer.id,
        notes=req.notes,
    )
    return req
