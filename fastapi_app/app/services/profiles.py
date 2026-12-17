from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models import (
    AccountRoleType,
    AppRoles,
    ApprovalStatus,
    ProfileApprovalRequest,
    ProfileApprovalType,
    Role,
    User,
)
from app.security import hash_password
from app.services.accounting import ensure_user_account, log_audit


def process_profile_approval(
    db: Session,
    request_id: int,
    reviewer: User,
    approved: bool,
    notes: Optional[str] = None,
) -> ProfileApprovalRequest:
    req = (
        db.query(ProfileApprovalRequest)
        .filter(ProfileApprovalRequest.id == request_id)
        .first()
    )
    if not req:
        raise ValueError("Profile approval request was not found.")
    if req.status != ApprovalStatus.Pending:
        raise ValueError("This profile request has already been processed.")

    if not approved and (not notes or not notes.strip()):
        raise ValueError("A rejection comment is required before returning a profile request.")

    if (
        req.requested_by_user_id
        and req.requested_by_user_id == reviewer.id
        and not reviewer.has_any_role(AppRoles.ADMIN)
    ):
        raise ValueError("Segregation of duties: makers cannot self-approve their own requests.")

    req.reviewed_by_user_id = reviewer.id
    req.reviewed_at = datetime.now(timezone.utc)
    req.status = ApprovalStatus.Approved if approved else ApprovalStatus.Rejected
    if notes and notes.strip():
        req.notes = notes.strip()

    if approved:
        if req.request_type in (ProfileApprovalType.Create, ProfileApprovalType.Edit):
            user = None
            if req.target_user_id:
                user = db.query(User).filter(User.id == req.target_user_id).first()
            if not user and req.email:
                user = db.query(User).filter(User.email == req.email).first()

            if not user:
                user = User(
                    email=req.email.strip().lower(),
                    password_hash=hash_password("Password@123"),
                    first_name=req.first_name.strip(),
                    last_name=req.last_name.strip(),
                    phone_number=req.phone_number,
                    address=req.address,
                    city=req.city,
                    country=req.country,
                    national_id=req.national_id,
                    department=req.department,
                    branch_code=req.branch_code,
                    designation=req.designation,
                    account_role_type=req.account_role_type,
                    user_type=req.user_type,
                    is_active=True,
                    is_kyc_complete=True,
                )
                db.add(user)
                db.flush()
                req.target_user_id = user.id
            else:
                user.first_name = req.first_name.strip()
                user.last_name = req.last_name.strip()
                user.email = req.email.strip().lower()
                user.phone_number = req.phone_number
                user.address = req.address
                user.city = req.city
                user.country = req.country
                user.national_id = req.national_id
                user.department = req.department
                user.branch_code = req.branch_code
                user.designation = req.designation
                user.account_role_type = req.account_role_type
                user.user_type = req.user_type
                user.is_active = True

            role_names = [
                r.strip()
                for r in (req.requested_roles or "").split(",")
                if r.strip()
            ]
            if req.account_role_type and req.account_role_type not in role_names:
                role_names.insert(0, req.account_role_type)

            if role_names:
                roles = db.query(Role).filter(Role.name.in_(role_names)).all()
                user.roles = roles
                if not user.account_role_type and roles:
                    user.account_role_type = roles[0].name
                user.is_admin = AppRoles.ADMIN in [r.name for r in roles]

            # Auto-provision corresponding sub-ledger account for financial roles
            if user.account_role_type in (
                AccountRoleType.Cashier.value,
                AccountRoleType.Merchant.value,
                AccountRoleType.Debtor.value,
            ):
                ensure_user_account(db, user, AccountRoleType(user.account_role_type))

        elif req.request_type == ProfileApprovalType.Delete and req.target_user_id:
            target = db.query(User).filter(User.id == req.target_user_id).first()
            if target:
                target.is_active = False

        elif req.request_type == ProfileApprovalType.PasswordReset and req.target_user_id:
            target = db.query(User).filter(User.id == req.target_user_id).first()
            if target:
                target.password_hash = hash_password("Password@123")

    log_audit(
        db,
        action="ProfileRequestApproved" if approved else "ProfileRequestRejected",
        entity_type="ProfileApprovalRequest",
        entity_id=str(req.id),
        description=(
            f"{'Approved' if approved else 'Rejected'} {req.request_type.value} profile request "
            f"for {req.first_name} {req.last_name}."
        ),
        performed_by_user_id=reviewer.id,
        target_user_id=req.target_user_id,
        notes=req.notes,
    )
    return req
