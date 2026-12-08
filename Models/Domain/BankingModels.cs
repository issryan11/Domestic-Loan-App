namespace TCS.Models.Domain;

public static class AppRoles
{
    public const string Admin = "Admin";
    public const string BranchManager = "BranchManager";
    public const string RelationshipOfficer = "RelationshipOfficer";
    public const string CreditOfficer = "CreditOfficer";
    public const string Checker = "Checker";
    public const string Approver = "Approver";
    public const string Cashier = "Cashier";
    public const string Merchant = "Merchant";
    public const string Debtor = "Debtor";

    public static readonly string[] AllRoles =
    [
        Admin,
        BranchManager,
        RelationshipOfficer,
        CreditOfficer,
        Checker,
        Approver,
        Cashier,
        Merchant,
        Debtor
    ];
}

public enum ScreenViewType
{
    Maker = 0,
    Checker = 1,
    Approver = 2,
    Viewer = 3
}

public enum CreditRequestStatus
{
    Draft = 0,
    Submitted = 1,
    PendingReview = 2,
    Approved = 3,
    Rejected = 4,
    Cancelled = 5
}

public enum AccountRoleType
{
    GeneralLedger = 0,
    Cashier = 1,
    Merchant = 2,
    Debtor = 3,
    Admin = 4
}

public enum PaymentScheduleType
{
    Daily = 0,
    Weekly = 1,
    Monthly = 2,
    Quarterly = 3,
    Annually = 4
}

public enum CreditType
{
    WorkingCapital = 0,
    AssetFinance = 1,
    TradeFinance = 2,
    MicroLoan = 3,
    Agribusiness = 4,
    Other = 5
}

public class ApplicationFunction
{
    public int Id { get; set; }
    public string Code { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string ControllerName { get; set; } = string.Empty;
    public string ActionName { get; set; } = string.Empty;
    public string Area { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public bool IsEnabled { get; set; } = true;
    public ScreenViewType DefaultViewType { get; set; } = ScreenViewType.Maker;
    public ICollection<RoleFunctionAccess> RoleAccess { get; set; } = new List<RoleFunctionAccess>();
}

public class RoleFunctionAccess
{
    public int Id { get; set; }
    public string RoleName { get; set; } = string.Empty;
    public int ApplicationFunctionId { get; set; }
    public ApplicationFunction ApplicationFunction { get; set; } = null!;
    public bool CanViewMaker { get; set; } = true;
    public bool CanViewChecker { get; set; } = false;
    public bool CanViewApprover { get; set; } = false;
}

public class KycFieldConfiguration
{
    public int Id { get; set; }
    public string FieldName { get; set; } = string.Empty;
    public string Label { get; set; } = string.Empty;
    public string Section { get; set; } = string.Empty;
    public string DataType { get; set; } = "string";
    public bool IsRequired { get; set; }
    public bool IsEnabled { get; set; } = true;
    public ScreenViewType ViewType { get; set; } = ScreenViewType.Maker;
    public string RoleName { get; set; } = string.Empty;
    public ICollection<KycProfileValue> ProfileValues { get; set; } = new List<KycProfileValue>();
}

public class KycProfileValue
{
    public int Id { get; set; }
    public string ApplicationUserId { get; set; } = string.Empty;
    public ApplicationUser ApplicationUser { get; set; } = null!;
    public int KycFieldConfigurationId { get; set; }
    public KycFieldConfiguration KycFieldConfiguration { get; set; } = null!;
    public string Value { get; set; } = string.Empty;
}

public class CreditFacilityRequest
{
    public int Id { get; set; }
    public string ReferenceNumber { get; set; } = string.Empty;
    public string CustomerName { get; set; } = string.Empty;
    public string ProductType { get; set; } = string.Empty;
    public CreditType CreditType { get; set; } = CreditType.WorkingCapital;
    public string BusinessSector { get; set; } = string.Empty;
    public decimal RequestedAmount { get; set; }
    public decimal? ApprovedAmount { get; set; }
    public string Purpose { get; set; } = string.Empty;
    public string Status { get; set; } = nameof(CreditRequestStatus.Draft);
    public string? GuarantorName { get; set; }
    public string? GuarantorPhone { get; set; }
    public string? BusinessAddress { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? ReviewedAt { get; set; }
    public string? CreatedById { get; set; }
    public ApplicationUser? CreatedBy { get; set; }
    public string? ReviewedById { get; set; }
    public ApplicationUser? ReviewedBy { get; set; }
    public ICollection<CreditFacilityDocument> Documents { get; set; } = new List<CreditFacilityDocument>();
}

public class CreditFacilityDocument
{
    public int Id { get; set; }
    public int CreditFacilityRequestId { get; set; }
    public CreditFacilityRequest CreditFacilityRequest { get; set; } = null!;
    public string DocumentType { get; set; } = string.Empty;
    public string FileName { get; set; } = string.Empty;
    public string StoredFileName { get; set; } = string.Empty;
    public string ContentType { get; set; } = string.Empty;
    public long FileSize { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class UserAccount
{
    public int Id { get; set; }
    public string AccountNumber { get; set; } = string.Empty;
    public string AccountName { get; set; } = string.Empty;
    public AccountRoleType AccountRoleType { get; set; }
    public decimal CurrentBalance { get; set; }
    public decimal FundingAmount { get; set; }
    public decimal PenaltyAmount { get; set; }
    public int MissedPaymentsCount { get; set; }
    public string? OwnerUserId { get; set; }
    public ApplicationUser? OwnerUser { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public ICollection<LedgerEntry> Entries { get; set; } = new List<LedgerEntry>();
}

public class UserBalanceOption
{
    public string UserId { get; set; } = string.Empty;
    public string FullName { get; set; } = string.Empty;
    public decimal CurrentBalance { get; set; }
    public string DisplayText => $"{FullName} - Balance: {CurrentBalance:C}";
}

public class PaymentSchedule
{
    public int Id { get; set; }
    public string FundingReferenceNumber { get; set; } = string.Empty;
    public string CashierUserId { get; set; } = string.Empty;
    public ApplicationUser? CashierUser { get; set; }
    public string MerchantUserId { get; set; } = string.Empty;
    public ApplicationUser? MerchantUser { get; set; }
    public DateTime RepaymentStartDate { get; set; }
    public DateTime RepaymentEndDate { get; set; }
    public PaymentScheduleType ScheduleType { get; set; } = PaymentScheduleType.Monthly;
    public int InstallmentCount { get; set; } = 1;
    public string? Notes { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? UpdatedAt { get; set; }
    public ICollection<FundingDocument> Documents { get; set; } = new List<FundingDocument>();
}

public class FundingDocument
{
    public int Id { get; set; }
    public int FundingScheduleId { get; set; }
    public PaymentSchedule PaymentSchedule { get; set; } = null!;
    public string FileName { get; set; } = string.Empty;
    public string StoredFileName { get; set; } = string.Empty;
    public string ContentType { get; set; } = string.Empty;
    public long FileSize { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public enum TransactionApprovalType
{
    Edit = 0,
    Reverse = 1,
    Create = 2
}

public enum ProfileApprovalType
{
    Create = 0,
    Edit = 1,
    Delete = 2,
    PasswordReset = 3
}

public enum ApprovalStatus
{
    Pending = 0,
    Approved = 1,
    Rejected = 2
}

public class ProfileApprovalRequest
{
    public int Id { get; set; }
    public ProfileApprovalType RequestType { get; set; } = ProfileApprovalType.Create;
    public ApprovalStatus Status { get; set; } = ApprovalStatus.Pending;

    public string? TargetUserId { get; set; }
    public ApplicationUser? TargetUser { get; set; }

    public string? RequestedByUserId { get; set; }
    public ApplicationUser? RequestedByUser { get; set; }

    public string? ReviewedByUserId { get; set; }
    public ApplicationUser? ReviewedByUser { get; set; }

    public string FirstName { get; set; } = string.Empty;
    public string LastName { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string? PhoneNumber { get; set; }
    public string? Address { get; set; }
    public string? City { get; set; }
    public string? Country { get; set; }
    public string? NationalId { get; set; }
    public string? Department { get; set; }
    public string? BranchCode { get; set; }
    public string? Designation { get; set; }
    public string? AccountRoleType { get; set; }
    public UserType UserType { get; set; } = UserType.Customer;
    public string RequestedRoles { get; set; } = string.Empty;
    public string? Notes { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? ReviewedAt { get; set; }
}

public class AuditTrailEntry
{
    public int Id { get; set; }
    public string Action { get; set; } = string.Empty;
    public string EntityType { get; set; } = string.Empty;
    public string? EntityId { get; set; }
    public string Description { get; set; } = string.Empty;
    public string? Notes { get; set; }
    public string? PerformedByUserId { get; set; }
    public ApplicationUser? PerformedByUser { get; set; }
    public string? TargetUserId { get; set; }
    public ApplicationUser? TargetUser { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class TransactionApprovalRequest
{
    public int Id { get; set; }
    public int? LedgerEntryId { get; set; }
    public LedgerEntry? LedgerEntry { get; set; }
    public TransactionApprovalType ApprovalType { get; set; } = TransactionApprovalType.Edit;
    public ApprovalStatus Status { get; set; } = ApprovalStatus.Pending;

    public string? RequestedByUserId { get; set; }
    public ApplicationUser? RequestedByUser { get; set; }

    public string? ReviewedByUserId { get; set; }
    public ApplicationUser? ReviewedByUser { get; set; }

    public string? RequestedCashierUserId { get; set; }
    public string? RequestedBeneficiaryUserId { get; set; }
    public string RequestedEntryType { get; set; } = string.Empty;
    public decimal RequestedAmount { get; set; }
    public string RequestedNarrative { get; set; } = string.Empty;
    public string RequestedReferenceNumber { get; set; } = string.Empty;
    public string? Notes { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? ReviewedAt { get; set; }
}

public class LedgerEntry
{
    public int Id { get; set; }
    public int AccountId { get; set; }
    public UserAccount Account { get; set; } = null!;
    public int? CounterAccountId { get; set; }
    public UserAccount? CounterAccount { get; set; }
    public string EntryType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public decimal RunningBalance { get; set; }
    public string Narrative { get; set; } = string.Empty;
    public string ReferenceNumber { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public string? CreatedByUserId { get; set; }
    public ApplicationUser? CreatedByUser { get; set; }
}

public class UserTransactionHistoryRow
{
    public DateTime TransactionDate { get; set; }
    public string ReferenceNumber { get; set; } = string.Empty;
    public string Narrative { get; set; } = string.Empty;
    public string EntryType { get; set; } = string.Empty;
    public decimal DebitAmount { get; set; }
    public decimal CreditAmount { get; set; }
    public decimal BalanceAfter { get; set; }
}

public class ReportRow
{
    public string Title { get; set; } = string.Empty;
    public Dictionary<string, string> Values { get; set; } = new(StringComparer.OrdinalIgnoreCase);
}
