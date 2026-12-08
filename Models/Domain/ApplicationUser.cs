using Microsoft.AspNetCore.Identity;

namespace TCS.Models.Domain;

public enum UserType
{
    Staff = 0,
    Merchant = 1,
    Debtor = 2,
    Customer = 3,
    Partner = 4
}

public class ApplicationUser : IdentityUser
{
    public string FirstName { get; set; } = string.Empty;
    public string LastName { get; set; } = string.Empty;
    public string? MiddleName { get; set; }
    public string? NationalId { get; set; }
    public string? EmployeeNumber { get; set; }
    public string? BranchCode { get; set; }
    public string? Department { get; set; }
    public string? Designation { get; set; }
    public string? Address { get; set; }
    public string? City { get; set; }
    public string? Country { get; set; }
    public UserType UserType { get; set; } = UserType.Customer;
    public DateTime? DateOfBirth { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public bool IsAdmin { get; set; }
    public bool IsKycComplete { get; set; }
    public bool IsActive { get; set; } = true;
    public string? AccountRoleType { get; set; }

    public ICollection<KycProfileValue> KycProfileValues { get; set; } = new List<KycProfileValue>();
    public ICollection<CreditFacilityRequest> CreatedFacilityRequests { get; set; } = new List<CreditFacilityRequest>();
    public ICollection<CreditFacilityRequest> ReviewedFacilityRequests { get; set; } = new List<CreditFacilityRequest>();
}
