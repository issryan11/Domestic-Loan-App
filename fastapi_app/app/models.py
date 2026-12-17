from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AppRoles:
    ADMIN = "Admin"
    BRANCH_MANAGER = "BranchManager"
    RELATIONSHIP_OFFICER = "RelationshipOfficer"
    CREDIT_OFFICER = "CreditOfficer"
    CHECKER = "Checker"
    APPROVER = "Approver"
    CASHIER = "Cashier"
    MERCHANT = "Merchant"
    DEBTOR = "Debtor"

    ALL_ROLES = [
        ADMIN,
        BRANCH_MANAGER,
        RELATIONSHIP_OFFICER,
        CREDIT_OFFICER,
        CHECKER,
        APPROVER,
        CASHIER,
        MERCHANT,
        DEBTOR,
    ]


class UserType(str, enum.Enum):
    Staff = "Staff"
    Merchant = "Merchant"
    Debtor = "Debtor"
    Customer = "Customer"
    Partner = "Partner"


class ScreenViewType(str, enum.Enum):
    Maker = "Maker"
    Checker = "Checker"
    Approver = "Approver"
    Viewer = "Viewer"


class CreditRequestStatus(str, enum.Enum):
    Draft = "Draft"
    Submitted = "Submitted"
    PendingReview = "PendingReview"
    Approved = "Approved"
    Rejected = "Rejected"
    Cancelled = "Cancelled"


class AccountRoleType(str, enum.Enum):
    GeneralLedger = "GeneralLedger"
    Cashier = "Cashier"
    Merchant = "Merchant"
    Debtor = "Debtor"
    Admin = "Admin"


class PaymentScheduleType(str, enum.Enum):
    Daily = "Daily"
    Weekly = "Weekly"
    Monthly = "Monthly"
    Quarterly = "Quarterly"
    Annually = "Annually"


class CreditType(str, enum.Enum):
    WorkingCapital = "WorkingCapital"
    AssetFinance = "AssetFinance"
    TradeFinance = "TradeFinance"
    MicroLoan = "MicroLoan"
    Agribusiness = "Agribusiness"
    Other = "Other"


class TransactionApprovalType(str, enum.Enum):
    Edit = "Edit"
    Reverse = "Reverse"
    Create = "Create"


class ProfileApprovalType(str, enum.Enum):
    Create = "Create"
    Edit = "Edit"
    Delete = "Delete"
    PasswordReset = "PasswordReset"


class ApprovalStatus(str, enum.Enum):
    Pending = "Pending"
    Approved = "Approved"
    Rejected = "Rejected"


user_roles_table = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", Integer, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
)


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    users: Mapped[list["User"]] = relationship(
        "User", secondary=user_roles_table, back_populates="roles"
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    email: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    first_name: Mapped[str] = mapped_column(String(120), default="")
    last_name: Mapped[str] = mapped_column(String(120), default="")
    middle_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    phone_number: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    national_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    employee_number: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    branch_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    designation: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    user_type: Mapped[UserType] = mapped_column(
        SAEnum(UserType, native_enum=False), default=UserType.Customer
    )
    account_role_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_kyc_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    roles: Mapped[list[Role]] = relationship(
        "Role", secondary=user_roles_table, back_populates="users", lazy="selectin"
    )
    accounts: Mapped[list["UserAccount"]] = relationship(
        "UserAccount", back_populates="owner_user", cascade="all, delete-orphan"
    )
    kyc_values: Mapped[list["KycProfileValue"]] = relationship(
        "KycProfileValue", back_populates="user", cascade="all, delete-orphan"
    )

    @property
    def full_name(self) -> str:
        full = f"{self.first_name or ''} {self.last_name or ''}".strip()
        return full or self.email

    @property
    def initials(self) -> str:
        first = (self.first_name or self.email or "T")[0].upper()
        second = (self.last_name[0].upper() if self.last_name else "")
        return f"{first}{second}"

    @property
    def role_names(self) -> list[str]:
        return [r.name for r in self.roles]

    def has_any_role(self, *names: str) -> bool:
        current = set(self.role_names)
        if self.account_role_type:
            current.add(self.account_role_type)
        if self.is_admin:
            current.add(AppRoles.ADMIN)
        return any(n in current for n in names)


class ApplicationFunction(Base):
    __tablename__ = "application_functions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    controller_name: Mapped[str] = mapped_column(String(120), default="")
    action_name: Mapped[str] = mapped_column(String(120), default="")
    description: Mapped[str] = mapped_column(String(500), default="")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    default_view_type: Mapped[ScreenViewType] = mapped_column(
        SAEnum(ScreenViewType, native_enum=False), default=ScreenViewType.Maker
    )

    role_access: Mapped[list["RoleFunctionAccess"]] = relationship(
        "RoleFunctionAccess", back_populates="function", cascade="all, delete-orphan"
    )


class RoleFunctionAccess(Base):
    __tablename__ = "role_function_accesses"
    __table_args__ = (
        UniqueConstraint("role_name", "application_function_id", name="uq_role_func"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    role_name: Mapped[str] = mapped_column(String(80), nullable=False)
    application_function_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("application_functions.id", ondelete="CASCADE")
    )
    can_view_maker: Mapped[bool] = mapped_column(Boolean, default=True)
    can_view_checker: Mapped[bool] = mapped_column(Boolean, default=False)
    can_view_approver: Mapped[bool] = mapped_column(Boolean, default=False)

    function: Mapped[ApplicationFunction] = relationship(
        "ApplicationFunction", back_populates="role_access"
    )


class KycFieldConfiguration(Base):
    __tablename__ = "kyc_field_configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    field_name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    label: Mapped[str] = mapped_column(String(150), nullable=False)
    section: Mapped[str] = mapped_column(String(120), default="KYC")
    data_type: Mapped[str] = mapped_column(String(50), default="string")
    is_required: Mapped[bool] = mapped_column(Boolean, default=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    view_type: Mapped[ScreenViewType] = mapped_column(
        SAEnum(ScreenViewType, native_enum=False), default=ScreenViewType.Maker
    )
    role_name: Mapped[str] = mapped_column(String(80), default=AppRoles.RELATIONSHIP_OFFICER)


class KycProfileValue(Base):
    __tablename__ = "kyc_profile_values"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    field_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("kyc_field_configurations.id", ondelete="CASCADE"), nullable=False
    )
    value: Mapped[str] = mapped_column(Text, default="")

    user: Mapped[User] = relationship("User", back_populates="kyc_values")
    field: Mapped[KycFieldConfiguration] = relationship("KycFieldConfiguration")


class CreditFacilityRequest(Base):
    __tablename__ = "credit_facility_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reference_number: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    customer_name: Mapped[str] = mapped_column(String(200), nullable=False)
    product_type: Mapped[str] = mapped_column(String(120), nullable=False)
    credit_type: Mapped[CreditType] = mapped_column(
        SAEnum(CreditType, native_enum=False), default=CreditType.WorkingCapital
    )
    business_sector: Mapped[str] = mapped_column(String(120), default="Commerce")
    requested_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    approved_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2), nullable=True)
    purpose: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[CreditRequestStatus] = mapped_column(
        SAEnum(CreditRequestStatus, native_enum=False), default=CreditRequestStatus.Submitted
    )
    guarantor_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    guarantor_phone: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    business_address: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    review_notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_by_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    created_by: Mapped[Optional[User]] = relationship("User", foreign_keys=[created_by_id])
    reviewed_by: Mapped[Optional[User]] = relationship("User", foreign_keys=[reviewed_by_id])


class UserAccount(Base):
    __tablename__ = "user_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    account_name: Mapped[str] = mapped_column(String(200), nullable=False)
    account_role_type: Mapped[AccountRoleType] = mapped_column(
        SAEnum(AccountRoleType, native_enum=False), nullable=False
    )
    current_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"))
    funding_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"))
    penalty_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"))
    missed_payments_count: Mapped[int] = mapped_column(Integer, default=0)
    owner_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    owner_user: Mapped[Optional[User]] = relationship("User", back_populates="accounts")
    entries: Mapped[list["LedgerEntry"]] = relationship(
        "LedgerEntry",
        back_populates="account",
        foreign_keys="LedgerEntry.account_id",
        cascade="all, delete-orphan",
    )


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("user_accounts.id", ondelete="CASCADE"), nullable=False
    )
    counter_account_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("user_accounts.id", ondelete="SET NULL"), nullable=True
    )
    entry_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    running_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    narrative: Mapped[str] = mapped_column(String(500), default="")
    reference_number: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    account: Mapped[UserAccount] = relationship(
        "UserAccount", foreign_keys=[account_id], back_populates="entries"
    )
    counter_account: Mapped[Optional[UserAccount]] = relationship(
        "UserAccount", foreign_keys=[counter_account_id]
    )
    created_by_user: Mapped[Optional[User]] = relationship("User")


class PaymentSchedule(Base):
    __tablename__ = "payment_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    funding_reference_number: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    cashier_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    merchant_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    repayment_start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    repayment_end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    schedule_type: Mapped[PaymentScheduleType] = mapped_column(
        SAEnum(PaymentScheduleType, native_enum=False), default=PaymentScheduleType.Monthly
    )
    installment_count: Mapped[int] = mapped_column(Integer, default=1)
    notes: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    cashier_user: Mapped[Optional[User]] = relationship("User", foreign_keys=[cashier_user_id])
    merchant_user: Mapped[Optional[User]] = relationship("User", foreign_keys=[merchant_user_id])
    documents: Mapped[list["FundingDocument"]] = relationship(
        "FundingDocument", back_populates="payment_schedule", cascade="all, delete-orphan"
    )


class FundingDocument(Base):
    __tablename__ = "funding_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    funding_schedule_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("payment_schedules.id", ondelete="CASCADE"), nullable=False
    )
    file_name: Mapped[str] = mapped_column(String(250), nullable=False)
    stored_file_name: Mapped[str] = mapped_column(String(250), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), default="application/pdf")
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    payment_schedule: Mapped[PaymentSchedule] = relationship(
        "PaymentSchedule", back_populates="documents"
    )


class TransactionApprovalRequest(Base):
    __tablename__ = "transaction_approval_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ledger_entry_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("ledger_entries.id", ondelete="SET NULL"), nullable=True
    )
    approval_type: Mapped[TransactionApprovalType] = mapped_column(
        SAEnum(TransactionApprovalType, native_enum=False), default=TransactionApprovalType.Create
    )
    status: Mapped[ApprovalStatus] = mapped_column(
        SAEnum(ApprovalStatus, native_enum=False), default=ApprovalStatus.Pending
    )
    requested_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    requested_cashier_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    requested_beneficiary_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    requested_entry_type: Mapped[str] = mapped_column(String(80), default="")
    requested_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"))
    requested_narrative: Mapped[str] = mapped_column(String(500), default="")
    requested_reference_number: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    ledger_entry: Mapped[Optional[LedgerEntry]] = relationship("LedgerEntry")
    requested_by_user: Mapped[Optional[User]] = relationship(
        "User", foreign_keys=[requested_by_user_id]
    )
    reviewed_by_user: Mapped[Optional[User]] = relationship(
        "User", foreign_keys=[reviewed_by_user_id]
    )


class ProfileApprovalRequest(Base):
    __tablename__ = "profile_approval_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_type: Mapped[ProfileApprovalType] = mapped_column(
        SAEnum(ProfileApprovalType, native_enum=False), default=ProfileApprovalType.Create
    )
    status: Mapped[ApprovalStatus] = mapped_column(
        SAEnum(ApprovalStatus, native_enum=False), default=ApprovalStatus.Pending
    )
    target_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    requested_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    first_name: Mapped[str] = mapped_column(String(120), default="")
    last_name: Mapped[str] = mapped_column(String(120), default="")
    email: Mapped[str] = mapped_column(String(200), default="")
    phone_number: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    national_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    branch_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    designation: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    account_role_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    user_type: Mapped[UserType] = mapped_column(
        SAEnum(UserType, native_enum=False), default=UserType.Customer
    )
    requested_roles: Mapped[str] = mapped_column(String(500), default="")
    notes: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    target_user: Mapped[Optional[User]] = relationship("User", foreign_keys=[target_user_id])
    requested_by_user: Mapped[Optional[User]] = relationship(
        "User", foreign_keys=[requested_by_user_id]
    )
    reviewed_by_user: Mapped[Optional[User]] = relationship(
        "User", foreign_keys=[reviewed_by_user_id]
    )


class AuditTrailEntry(Base):
    __tablename__ = "audit_trail_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    description: Mapped[str] = mapped_column(String(500), default="")
    notes: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    performed_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    target_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    performed_by_user: Mapped[Optional[User]] = relationship(
        "User", foreign_keys=[performed_by_user_id]
    )
    target_user: Mapped[Optional[User]] = relationship("User", foreign_keys=[target_user_id])
