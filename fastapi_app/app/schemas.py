from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models import (
    AccountRoleType,
    ApprovalStatus,
    CreditRequestStatus,
    CreditType,
    PaymentScheduleType,
    ProfileApprovalType,
    ScreenViewType,
    TransactionApprovalType,
    UserType,
)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user_email: str
    roles: list[str]


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, pattern=r"^[^@\s]+@[^@\s]+$")
    password: str


class DashboardMetricsOut(BaseModel):
    current_user_name: str
    current_user_role: str
    total_users: int
    active_users: int
    total_merchants: int
    total_debtors: int
    total_cashiers: int
    total_portal_balance: Decimal
    total_disbursed: Decimal
    total_repaid: Decimal
    total_outstanding: Decimal
    total_missed_payments: int
    total_penalty: Decimal
    facility_requests_count: int
    pending_tx_approvals: int
    pending_profile_approvals: int


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    first_name: str
    last_name: str
    phone_number: Optional[str] = None
    national_id: Optional[str] = None
    branch_code: Optional[str] = None
    department: Optional[str] = None
    designation: Optional[str] = None
    user_type: UserType
    account_role_type: Optional[str] = None
    is_active: bool
    is_kyc_complete: bool
    roles: list[str] = []
    created_at: datetime


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_number: str
    account_name: str
    account_role_type: AccountRoleType
    current_balance: Decimal
    funding_amount: Decimal
    penalty_amount: Decimal
    missed_payments_count: int
    owner_user_id: Optional[str] = None
    owner_name: str = "System Control"
    is_active: bool
    created_at: datetime


class LedgerEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    account_name: str
    counter_account_id: Optional[int] = None
    counter_account_name: Optional[str] = None
    entry_type: str
    amount: Decimal
    running_balance: Decimal
    narrative: str
    reference_number: str
    created_at: datetime


class FundingRequestIn(BaseModel):
    cashier_user_id: str
    merchant_user_id: str
    amount: Decimal = Field(gt=0)
    reference_number: Optional[str] = None
    narrative: str
    repayment_start_date: datetime
    repayment_end_date: datetime
    schedule_type: PaymentScheduleType = PaymentScheduleType.Monthly
    installment_count: int = Field(default=1, ge=1)


class RepaymentRequestIn(BaseModel):
    debtor_user_id: str
    cashier_user_id: str
    amount: Decimal = Field(gt=0)
    reference_number: Optional[str] = None
    narrative: str


class ApprovalDecisionIn(BaseModel):
    approved: bool
    notes: Optional[str] = None


class FacilityRequestIn(BaseModel):
    customer_name: str
    product_type: str
    credit_type: CreditType = CreditType.WorkingCapital
    business_sector: str = "Commerce"
    requested_amount: Decimal = Field(gt=0)
    purpose: str
    guarantor_name: Optional[str] = None
    guarantor_phone: Optional[str] = None
    business_address: Optional[str] = None


class FacilityDecisionIn(BaseModel):
    status: CreditRequestStatus
    approved_amount: Optional[Decimal] = None
    review_notes: Optional[str] = None


class FacilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference_number: str
    customer_name: str
    product_type: str
    credit_type: CreditType
    business_sector: str
    requested_amount: Decimal
    approved_amount: Optional[Decimal] = None
    purpose: str
    status: CreditRequestStatus
    guarantor_name: Optional[str] = None
    created_at: datetime


class TransactionApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ledger_entry_id: Optional[int] = None
    approval_type: TransactionApprovalType
    status: ApprovalStatus
    requested_entry_type: str
    requested_amount: Decimal
    requested_narrative: str
    requested_reference_number: str
    notes: Optional[str] = None
    created_at: datetime


class ProfileApprovalIn(BaseModel):
    request_type: ProfileApprovalType = ProfileApprovalType.Create
    target_user_id: Optional[str] = None
    first_name: str
    last_name: str
    email: str = Field(min_length=3, pattern=r"^[^@\s]+@[^@\s]+$")
    phone_number: Optional[str] = None
    national_id: Optional[str] = None
    branch_code: Optional[str] = None
    department: Optional[str] = None
    designation: Optional[str] = None
    user_type: UserType = UserType.Customer
    account_role_type: Optional[str] = None
    requested_roles: str = ""
    city: Optional[str] = None
    country: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None


class GlAccountIn(BaseModel):
    account_name: str
    account_number: str
    is_active: bool = True


class KycFieldUpdateIn(BaseModel):
    id: int
    role_name: str
    view_type: ScreenViewType
    is_required: bool
    is_enabled: bool
