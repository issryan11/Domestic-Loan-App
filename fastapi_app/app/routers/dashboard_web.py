from __future__ import annotations

from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import (
    AccountRoleType,
    AppRoles,
    CreditFacilityRequest,
    LedgerEntry,
    User,
    UserAccount,
)
from app.security import get_optional_user
from app.templating import render

router = APIRouter(tags=["Web Dashboard"])


@router.get("/")
def executive_dashboard(
    request: Request,
    current_user: Optional[User] = Depends(get_optional_user),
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
    cashier_liquidity = Decimal(
        str(
            db.query(func.coalesce(func.sum(UserAccount.current_balance), 0))
            .filter(UserAccount.account_role_type == AccountRoleType.Cashier)
            .scalar()
            or 0
        )
    )
    total_disbursed = Decimal(
        str(
            db.query(func.coalesce(func.sum(LedgerEntry.amount), 0))
            .filter(LedgerEntry.entry_type == "MERCHANT_PRINCIPAL_DEBIT")
            .scalar()
            or 0
        )
    )
    total_repaid = Decimal(
        str(
            db.query(func.coalesce(func.sum(LedgerEntry.amount), 0))
            .filter(LedgerEntry.entry_type == "DEBT_REPAYMENT_CREDIT")
            .scalar()
            or 0
        )
    )
    total_outstanding = max(Decimal("0.00"), total_disbursed - total_repaid)
    total_missed = int(
        db.query(func.coalesce(func.sum(UserAccount.missed_payments_count), 0)).scalar() or 0
    )
    total_penalty = Decimal(
        str(db.query(func.coalesce(func.sum(UserAccount.penalty_amount), 0)).scalar() or 0)
    )

    recent_entries = (
        db.query(LedgerEntry)
        .options(joinedload(LedgerEntry.account))
        .order_by(LedgerEntry.created_at.desc(), LedgerEntry.id.desc())
        .limit(6)
        .all()
    )
    recent_facilities = (
        db.query(CreditFacilityRequest)
        .order_by(CreditFacilityRequest.created_at.desc())
        .limit(4)
        .all()
    )

    is_admin_dashboard = False
    is_debtor_dashboard = False
    is_general_dashboard = False
    user_role = "Guest Preview"

    amount_taken = Decimal("0.00")
    amount_paid = Decimal("0.00")
    amount_outstanding = Decimal("0.00")
    missed_count = 0
    penalty_amount = Decimal("0.00")

    if current_user is not None:
        user_role = (
            current_user.role_names[0]
            if current_user.role_names
            else (current_user.account_role_type or "Operator")
        )
        if current_user.has_any_role(AppRoles.DEBTOR, AppRoles.MERCHANT):
            is_debtor_dashboard = True
            debtor_acct = (
                db.query(UserAccount)
                .filter(
                    UserAccount.owner_user_id == current_user.id,
                    UserAccount.account_role_type.in_(
                        [AccountRoleType.Merchant, AccountRoleType.Debtor]
                    ),
                )
                .first()
            )
            taken_entries = Decimal(
                str(
                    db.query(func.coalesce(func.sum(LedgerEntry.amount), 0))
                    .join(UserAccount, LedgerEntry.account_id == UserAccount.id)
                    .filter(
                        UserAccount.owner_user_id == current_user.id,
                        LedgerEntry.entry_type == "MERCHANT_PRINCIPAL_DEBIT",
                    )
                    .scalar()
                    or 0
                )
            )
            paid_entries = Decimal(
                str(
                    db.query(func.coalesce(func.sum(LedgerEntry.amount), 0))
                    .join(UserAccount, LedgerEntry.account_id == UserAccount.id)
                    .filter(
                        UserAccount.owner_user_id == current_user.id,
                        LedgerEntry.entry_type == "DEBT_REPAYMENT_CREDIT",
                    )
                    .scalar()
                    or 0
                )
            )
            amount_taken = (
                taken_entries
                if taken_entries > 0
                else abs(Decimal(str(debtor_acct.current_balance if debtor_acct else 0)))
            )
            amount_paid = paid_entries
            amount_outstanding = max(Decimal("0.00"), amount_taken - amount_paid)
            missed_count = debtor_acct.missed_payments_count if debtor_acct else 0
            penalty_amount = (
                Decimal(str(debtor_acct.penalty_amount))
                if debtor_acct and debtor_acct.penalty_amount > 0
                else (amount_outstanding * Decimal("0.05") * missed_count if missed_count > 0 else Decimal("0.00"))
            )
        elif current_user.has_any_role(
            AppRoles.ADMIN,
            AppRoles.BRANCH_MANAGER,
            AppRoles.CREDIT_OFFICER,
            AppRoles.APPROVER,
            AppRoles.CHECKER,
            AppRoles.CASHIER,
        ):
            is_admin_dashboard = True
        else:
            is_general_dashboard = True
    else:
        is_general_dashboard = True

    repayment_rate = (
        float(min(Decimal("100"), round((total_repaid / total_disbursed) * 100, 1)))
        if total_disbursed > 0
        else 0.0
    )
    active_rate = (
        round((active_users / total_users) * 100, 1) if total_users > 0 else 0.0
    )
    debtor_progress = (
        float(min(Decimal("100"), round((amount_paid / amount_taken) * 100, 1)))
        if amount_taken > 0
        else 0.0
    )

    return render(
        request,
        "dashboard/index.html",
        {
            "title": "Executive Dashboard",
            "section_name": "Executive Overview",
            "is_admin_dashboard": is_admin_dashboard,
            "is_debtor_dashboard": is_debtor_dashboard,
            "is_general_dashboard": is_general_dashboard,
            "user_role": user_role,
            "total_users": total_users,
            "active_users": active_users,
            "active_rate": active_rate,
            "total_merchants": total_merchants,
            "total_debtors": total_debtors,
            "total_cashiers": total_cashiers,
            "total_portal_balance": cashier_liquidity,
            "total_disbursed": total_disbursed,
            "total_repaid": total_repaid,
            "total_outstanding": total_outstanding,
            "repayment_rate": repayment_rate,
            "total_missed_payments": total_missed,
            "total_penalty": total_penalty,
            "amount_taken": amount_taken,
            "amount_paid": amount_paid,
            "amount_outstanding": amount_outstanding,
            "missed_count": missed_count,
            "penalty_amount": penalty_amount,
            "debtor_progress": debtor_progress,
            "recent_entries": recent_entries,
            "recent_facilities": recent_facilities,
        },
        db=db,
        current_user=current_user,
    )


@router.get("/privacy")
def privacy_page(
    request: Request,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return render(
        request,
        "dashboard/privacy.html",
        {
            "title": "Privacy & Compliance",
            "section_name": "Governance & Compliance",
        },
        db=db,
        current_user=current_user,
    )
