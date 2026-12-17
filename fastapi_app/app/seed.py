from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import (
    AccountRoleType,
    ApplicationFunction,
    AppRoles,
    ApprovalStatus,
    CreditFacilityRequest,
    CreditRequestStatus,
    CreditType,
    KycFieldConfiguration,
    PaymentSchedule,
    PaymentScheduleType,
    Role,
    RoleFunctionAccess,
    ScreenViewType,
    TransactionApprovalRequest,
    TransactionApprovalType,
    User,
    UserAccount,
    UserType,
)
from app.security import hash_password
from app.services.accounting import (
    ensure_user_account,
    fund_merchant_account,
    log_audit,
    record_debt_repayment,
)


def initialize_database(db: Session) -> None:
    # 1. Roles
    roles_by_name: dict[str, Role] = {}
    for role_name in AppRoles.ALL_ROLES:
        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            role = Role(name=role_name)
            db.add(role)
            db.flush()
        roles_by_name[role_name] = role

    # 2. Function Catalog
    if db.query(ApplicationFunction).count() == 0:
        catalog = [
            (
                "USER_PROFILE",
                "User Profile Management",
                "Profiles",
                "Index",
                "Create and maintain client and operator profiles with KYC controls.",
                ScreenViewType.Maker,
                [
                    (AppRoles.ADMIN, True, True, True),
                    (AppRoles.BRANCH_MANAGER, True, True, False),
                    (AppRoles.RELATIONSHIP_OFFICER, True, False, False),
                ],
            ),
            (
                "FACILITY_REQUEST",
                "Facility / Credit Request",
                "Facilities",
                "Index",
                "Capture customer credit facility requests from Maker to Checker to Approver.",
                ScreenViewType.Maker,
                [
                    (AppRoles.RELATIONSHIP_OFFICER, True, True, False),
                    (AppRoles.CREDIT_OFFICER, False, True, True),
                    (AppRoles.CHECKER, False, True, False),
                    (AppRoles.APPROVER, False, False, True),
                ],
            ),
            (
                "APPROVAL_QUEUE",
                "Approval Queue",
                "Accounting",
                "TransactionApprovals",
                "Review pending maker-checker ledger and profile operations.",
                ScreenViewType.Checker,
                [
                    (AppRoles.ADMIN, True, True, True),
                    (AppRoles.CREDIT_OFFICER, False, True, True),
                    (AppRoles.CHECKER, False, True, False),
                    (AppRoles.APPROVER, False, False, True),
                ],
            ),
            (
                "PARAMETERIZATION",
                "System Parameterization",
                "Admin",
                "Parameterization",
                "Runtime administration for KYC screen and field visibility.",
                ScreenViewType.Viewer,
                [(AppRoles.ADMIN, True, True, True)],
            ),
            (
                "REPORTING",
                "Reports and Regulatory Export",
                "Reports",
                "Index",
                "Export credit and ledger extracts to PDF, Excel, and CSV.",
                ScreenViewType.Viewer,
                [
                    (AppRoles.ADMIN, True, True, True),
                    (AppRoles.BRANCH_MANAGER, False, True, True),
                    (AppRoles.CREDIT_OFFICER, False, True, True),
                ],
            ),
        ]
        for code, name, ctrl, act, desc, vtype, accesses in catalog:
            fn = ApplicationFunction(
                code=code,
                name=name,
                controller_name=ctrl,
                action_name=act,
                description=desc,
                default_view_type=vtype,
                is_enabled=True,
            )
            db.add(fn)
            db.flush()
            for r_name, mk, ck, ap in accesses:
                db.add(
                    RoleFunctionAccess(
                        role_name=r_name,
                        application_function_id=fn.id,
                        can_view_maker=mk,
                        can_view_checker=ck,
                        can_view_approver=ap,
                    )
                )

    # 3. KYC Field Parameterization
    if db.query(KycFieldConfiguration).count() == 0:
        fields = [
            ("FirstName", "First Name", "Basic Identity", "string", True, ScreenViewType.Maker, AppRoles.RELATIONSHIP_OFFICER),
            ("LastName", "Last Name", "Basic Identity", "string", True, ScreenViewType.Maker, AppRoles.RELATIONSHIP_OFFICER),
            ("NationalId", "National ID", "KYC", "string", True, ScreenViewType.Checker, AppRoles.CHECKER),
            ("DateOfBirth", "Date of Birth", "KYC", "date", True, ScreenViewType.Maker, AppRoles.RELATIONSHIP_OFFICER),
            ("Address", "Residential Address", "KYC", "string", True, ScreenViewType.Maker, AppRoles.RELATIONSHIP_OFFICER),
            ("AnnualIncome", "Annual Income", "Financial Profile", "decimal", True, ScreenViewType.Maker, AppRoles.CREDIT_OFFICER),
            ("EmploymentStatus", "Employment Status", "Financial Profile", "string", False, ScreenViewType.Checker, AppRoles.CHECKER),
            ("RiskRating", "Risk Rating", "Approval", "string", False, ScreenViewType.Approver, AppRoles.APPROVER),
        ]
        for fname, label, section, dtype, req, vtype, rname in fields:
            db.add(
                KycFieldConfiguration(
                    field_name=fname,
                    label=label,
                    section=section,
                    data_type=dtype,
                    is_required=req,
                    is_enabled=True,
                    view_type=vtype,
                    role_name=rname,
                )
            )

    # 4. Seed Admin & Core Operators
    def upsert_user(
        email: str,
        password: str,
        first_name: str,
        last_name: str,
        role_name: str,
        user_type: UserType,
        department: str,
        designation: str,
        branch_code: str = "BR-BJL-01",
        national_id: str = "GM-000000001",
        is_admin: bool = False,
    ) -> User:
        u = db.query(User).filter(User.email == email).first()
        if not u:
            u = User(
                email=email,
                password_hash=hash_password(password),
                first_name=first_name,
                last_name=last_name,
                department=department,
                designation=designation,
                branch_code=branch_code,
                national_id=national_id,
                user_type=user_type,
                account_role_type=role_name,
                is_admin=is_admin,
                is_kyc_complete=True,
                is_active=True,
                city="Banjul",
                country="The Gambia",
            )
            u.roles.append(roles_by_name[role_name])
            db.add(u)
            db.flush()
        return u

    admin = upsert_user(
        "admin@tcs.local",
        "Admin@123",
        "System",
        "Administrator",
        AppRoles.ADMIN,
        UserType.Staff,
        "Executive Operations",
        "Platform Administrator",
        national_id="GM-100000001",
        is_admin=True,
    )
    cashier = upsert_user(
        "cashier1@tcs.local",
        "Password@123",
        "Cashier",
        "One",
        AppRoles.CASHIER,
        UserType.Staff,
        "Treasury & Vault",
        "Principal Vault Cashier",
        national_id="GM-100000002",
    )
    merchant = upsert_user(
        "merchant1@tcs.local",
        "Password@123",
        "Merchant",
        "One",
        AppRoles.MERCHANT,
        UserType.Merchant,
        "Commercial Trade",
        "Managing Partner",
        national_id="GM-200000014",
    )
    debtor = upsert_user(
        "debtor1@tcs.local",
        "Password@123",
        "Debtor",
        "One",
        AppRoles.DEBTOR,
        UserType.Debtor,
        "Retail Agribusiness",
        "Proprietor",
        national_id="GM-300000029",
    )
    officer = upsert_user(
        "officer1@tcs.local",
        "Password@123",
        "Amina",
        "Ceesay",
        AppRoles.CREDIT_OFFICER,
        UserType.Staff,
        "Credit Origination",
        "Senior Credit Officer",
        national_id="GM-100000044",
    )

    # 5. Seed Control & Sub-Ledger Accounts
    gl_accounts = [
        ("GL-1000", "General Ledger Control"),
        ("GL-2100", "Microfinance Credit Portfolio"),
        ("GL-4100", "Facility Fee & Penalty Income"),
    ]
    for acct_no, acct_name in gl_accounts:
        if not db.query(UserAccount).filter(UserAccount.account_number == acct_no).first():
            db.add(
                UserAccount(
                    account_number=acct_no,
                    account_name=acct_name,
                    account_role_type=AccountRoleType.GeneralLedger,
                    current_balance=Decimal("0.00"),
                    is_active=True,
                )
            )
    db.flush()

    cashier_acct = ensure_user_account(
        db, cashier, AccountRoleType.Cashier, initial_balance=Decimal("250000.00")
    )
    ensure_user_account(db, merchant, AccountRoleType.Merchant)
    debtor_acct = ensure_user_account(db, debtor, AccountRoleType.Debtor)
    db.flush()

    # 6. Seed Realistic Initial Ledger Movements, Schedules, Facility Pipeline & Audit Trail
    if cashier_acct.current_balance == Decimal("250000.00") and db.query(CreditFacilityRequest).count() == 0:
        now = datetime.now(timezone.utc)

        # Initial funded facility & partial repayment so dashboard telemetry is immediately rich
        fund_merchant_account(
            db,
            cashier.id,
            merchant.id,
            Decimal("65000.00"),
            "FAC-2026-0101",
            "Working capital tranche — Banjul Commodity Import Facility",
            actor_user_id=admin.id,
        )
        record_debt_repayment(
            db,
            merchant.id,
            cashier.id,
            Decimal("20000.00"),
            "REP-2026-0102",
            "First scheduled monthly principal amortization",
            actor_user_id=cashier.id,
        )
        fund_merchant_account(
            db,
            cashier.id,
            debtor.id,
            Decimal("35000.00"),
            "FAC-2026-0103",
            "Seasonal groundnut & Casamance agribusiness facility",
            actor_user_id=admin.id,
        )
        debtor_acct.missed_payments_count = 1
        debtor_acct.penalty_amount = Decimal("1750.00")

        # Active payment schedules
        db.add_all(
            [
                PaymentSchedule(
                    funding_reference_number="FAC-2026-0101",
                    cashier_user_id=cashier.id,
                    merchant_user_id=merchant.id,
                    repayment_start_date=now - timedelta(days=30),
                    repayment_end_date=now + timedelta(days=150),
                    schedule_type=PaymentScheduleType.Monthly,
                    installment_count=6,
                    notes="6-month commercial working capital schedule",
                    is_active=True,
                ),
                PaymentSchedule(
                    funding_reference_number="FAC-2026-0103",
                    cashier_user_id=cashier.id,
                    merchant_user_id=debtor.id,
                    repayment_start_date=now - timedelta(days=45),
                    repayment_end_date=now + timedelta(days=135),
                    schedule_type=PaymentScheduleType.Monthly,
                    installment_count=6,
                    notes="Seasonal agribusiness harvest facility (1 installment overdue)",
                    is_active=True,
                ),
            ]
        )

        # One pending transaction approval request in the queue
        db.add(
            TransactionApprovalRequest(
                approval_type=TransactionApprovalType.Create,
                status=ApprovalStatus.Pending,
                requested_by_user_id=officer.id,
                requested_cashier_user_id=cashier.id,
                requested_beneficiary_user_id=merchant.id,
                requested_entry_type="Funding",
                requested_amount=Decimal("25000.00"),
                requested_narrative="Expansion inventory bridge tranche II",
                requested_reference_number="FAC-2026-0109",
                notes="Maker originated — awaiting Checker/Approver sign-off.",
            )
        )

        # Credit Facility Pipeline (feeds Facility Requests screen AND Regulatory Reports)
        db.add_all(
            [
                CreditFacilityRequest(
                    reference_number="CFR-2026-0041",
                    customer_name="Kairaba Trading & Logistics Ltd",
                    product_type="SME Revolving Credit",
                    credit_type=CreditType.TradeFinance,
                    business_sector="Import & Logistics",
                    requested_amount=Decimal("120000.00"),
                    approved_amount=Decimal("120000.00"),
                    purpose="Port of Banjul container clearance & inventory financing",
                    status=CreditRequestStatus.Approved,
                    guarantor_name="Lamin Jallow",
                    guarantor_phone="+220 772 4100",
                    business_address="14 Liberation Avenue, Banjul",
                    created_by_id=officer.id,
                    reviewed_by_id=admin.id,
                    reviewed_at=now - timedelta(days=4),
                ),
                CreditFacilityRequest(
                    reference_number="CFR-2026-0042",
                    customer_name="Kombo Green Agribusiness Co-op",
                    product_type="Seasonal Harvest Facility",
                    credit_type=CreditType.Agribusiness,
                    business_sector="Agriculture",
                    requested_amount=Decimal("75000.00"),
                    approved_amount=None,
                    purpose="Solar cold-chain storage & seed distribution",
                    status=CreditRequestStatus.PendingReview,
                    guarantor_name="Fatoumatta Bah",
                    guarantor_phone="+220 391 8820",
                    business_address="Brikama Highway, West Coast Region",
                    created_by_id=officer.id,
                ),
                CreditFacilityRequest(
                    reference_number="CFR-2026-0043",
                    customer_name="Senegambia Artisan Collective",
                    product_type="Domestic Micro-Enterprise Tranche",
                    credit_type=CreditType.MicroLoan,
                    business_sector="Light Manufacturing",
                    requested_amount=Decimal("32500.00"),
                    approved_amount=Decimal("30000.00"),
                    purpose="Workshop equipment upgrade and raw textile procurement",
                    status=CreditRequestStatus.Approved,
                    guarantor_name="Ousman Touray",
                    guarantor_phone="+220 214 9912",
                    business_address="Serekunda Market North",
                    created_by_id=officer.id,
                    reviewed_by_id=admin.id,
                    reviewed_at=now - timedelta(days=1),
                ),
                CreditFacilityRequest(
                    reference_number="CFR-2026-0044",
                    customer_name="Atlantic Solar & Hardware Supplies",
                    product_type="Asset Equipment Lease",
                    credit_type=CreditType.AssetFinance,
                    business_sector="Renewable Energy",
                    requested_amount=Decimal("95000.00"),
                    approved_amount=None,
                    purpose="Commercial inverter & battery stock acquisition",
                    status=CreditRequestStatus.Submitted,
                    guarantor_name="Modou Njie",
                    guarantor_phone="+220 701 5534",
                    business_address="Kairaba Avenue, Kanifing",
                    created_by_id=officer.id,
                ),
            ]
        )

        log_audit(
            db,
            action="SystemBootstrapped",
            entity_type="System",
            entity_id="TCS-CORE",
            description="Initialized TCS Sovereign roles, KYC parameterization matrix, GL control accounts, and baseline credit facilities.",
            performed_by_user_id=admin.id,
            notes="PostgreSQL 16 ledger online",
        )
        log_audit(
            db,
            action="FacilityApproved",
            entity_type="CreditFacilityRequest",
            entity_id="CFR-2026-0041",
            description="Authorized SME Revolving Credit facility of GMD 120,000.00 for Kairaba Trading & Logistics Ltd.",
            performed_by_user_id=admin.id,
            notes="Dual-control sign-off complete",
        )

    db.commit()
