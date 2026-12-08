using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using TCS.Data;
using TCS.Models.Domain;
using TCS.Services;

namespace TCS.Controllers;

[Authorize]
public class UserProfileController : Controller
{
    private readonly ApplicationDbContext _context;
    private readonly UserManager<ApplicationUser> _userManager;

    public UserProfileController(ApplicationDbContext context, UserManager<ApplicationUser> userManager)
    {
        _context = context;
        _userManager = userManager;
    }

    public async Task<IActionResult> Index()
    {
        var users = await _context.Users
            .OrderBy(x => x.LastName)
            .ThenBy(x => x.FirstName)
            .ToListAsync();

        var balances = await _context.UserAccounts
            .Where(x => x.OwnerUserId != null)
            .GroupBy(x => x.OwnerUserId!)
            .Select(group => new
            {
                OwnerUserId = group.Key,
                CurrentBalance = group.Sum(x => x.CurrentBalance)
            })
            .ToDictionaryAsync(x => x.OwnerUserId, x => x.CurrentBalance);

        var pendingApprovals = await _context.ProfileApprovalRequests
            .Include(x => x.TargetUser)
            .Include(x => x.RequestedByUser)
            .Where(x => x.Status == ApprovalStatus.Pending)
            .OrderByDescending(x => x.CreatedAt)
            .ToListAsync();

        ViewBag.PendingApprovals = pendingApprovals;
        ViewBag.UserAccountBalances = balances;
        return View(users);
    }

    [Authorize(Roles = AppRoles.Admin + "," + AppRoles.BranchManager + "," + AppRoles.RelationshipOfficer + "," + AppRoles.CreditOfficer + "," + AppRoles.Checker + "," + AppRoles.Approver)]
    public IActionResult Create()
    {
        return View("Request", new ProfileApprovalRequest
        {
            RequestType = ProfileApprovalType.Create,
            RequestedRoles = AppRoles.RelationshipOfficer,
            Status = ApprovalStatus.Pending
        });
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    [Authorize(Roles = AppRoles.Admin + "," + AppRoles.BranchManager + "," + AppRoles.RelationshipOfficer + "," + AppRoles.CreditOfficer + "," + AppRoles.Checker + "," + AppRoles.Approver)]
    public async Task<IActionResult> Create(ProfileApprovalRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.Email) || string.IsNullOrWhiteSpace(request.FirstName) || string.IsNullOrWhiteSpace(request.LastName))
        {
            ModelState.AddModelError(string.Empty, "First name, last name and email are required.");
            return View("Request", request);
        }

        request.RequestType = ProfileApprovalType.Create;
        request.Status = ApprovalStatus.Pending;
        request.RequestedByUserId = (await _userManager.GetUserAsync(User))?.Id;
        request.CreatedAt = DateTime.UtcNow;

        _context.ProfileApprovalRequests.Add(request);
        await _context.SaveChangesAsync();
        await LogAuditAsync(
            action: "ProfileRequestCreated",
            entityType: nameof(ProfileApprovalRequest),
            entityId: request.Id.ToString(),
            description: $"Submitted profile creation request for {request.FirstName} {request.LastName}.",
            targetUserId: request.TargetUserId,
            notes: request.Notes);

        TempData["StatusMessage"] = "Profile request submitted for approval.";
        return RedirectToAction(nameof(Index));
    }

    [Authorize(Roles = AppRoles.Admin + "," + AppRoles.BranchManager + "," + AppRoles.RelationshipOfficer + "," + AppRoles.CreditOfficer + "," + AppRoles.Checker + "," + AppRoles.Approver)]
    public async Task<IActionResult> Edit(string id)
    {
        var user = await _context.Users.FirstOrDefaultAsync(x => x.Id == id);
        if (user is null)
        {
            return NotFound();
        }

        var roles = await _userManager.GetRolesAsync(user);

        var request = new ProfileApprovalRequest
        {
            RequestType = ProfileApprovalType.Edit,
            TargetUserId = user.Id,
            FirstName = user.FirstName,
            LastName = user.LastName,
            Email = user.Email ?? string.Empty,
            PhoneNumber = user.PhoneNumber,
            Address = user.Address,
            City = user.City,
            Country = user.Country,
            NationalId = user.NationalId,
            Department = user.Department,
            BranchCode = user.BranchCode,
            Designation = user.Designation,
            AccountRoleType = user.AccountRoleType,
            UserType = user.UserType,
            RequestedRoles = string.Join(",", roles),
            Status = ApprovalStatus.Pending
        };

        return View("Request", request);
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    [Authorize(Roles = AppRoles.Admin + "," + AppRoles.BranchManager + "," + AppRoles.RelationshipOfficer + "," + AppRoles.CreditOfficer + "," + AppRoles.Checker + "," + AppRoles.Approver)]
    public async Task<IActionResult> Edit(ProfileApprovalRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.TargetUserId))
        {
            ModelState.AddModelError(string.Empty, "A target user must be specified.");
            return View("Request", request);
        }

        request.RequestType = ProfileApprovalType.Edit;
        request.Status = ApprovalStatus.Pending;
        request.RequestedByUserId = (await _userManager.GetUserAsync(User))?.Id;
        request.CreatedAt = DateTime.UtcNow;

        _context.ProfileApprovalRequests.Add(request);
        await _context.SaveChangesAsync();
        await LogAuditAsync(
            action: "ProfileRequestUpdated",
            entityType: nameof(ProfileApprovalRequest),
            entityId: request.Id.ToString(),
            description: $"Submitted profile update request for {request.FirstName} {request.LastName}.",
            targetUserId: request.TargetUserId,
            notes: request.Notes);

        TempData["StatusMessage"] = "Profile update request submitted for approval.";
        return RedirectToAction(nameof(Index));
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    [Authorize(Roles = AppRoles.Admin + "," + AppRoles.BranchManager + "," + AppRoles.RelationshipOfficer + "," + AppRoles.CreditOfficer + "," + AppRoles.Checker + "," + AppRoles.Approver)]
    public async Task<IActionResult> Delete(string id)
    {
        var user = await _context.Users.FirstOrDefaultAsync(x => x.Id == id);
        if (user is null)
        {
            return NotFound();
        }

        var request = new ProfileApprovalRequest
        {
            RequestType = ProfileApprovalType.Delete,
            TargetUserId = user.Id,
            FirstName = user.FirstName,
            LastName = user.LastName,
            Email = user.Email ?? string.Empty,
            RequestedByUserId = (await _userManager.GetUserAsync(User))?.Id,
            Status = ApprovalStatus.Pending,
            CreatedAt = DateTime.UtcNow,
            Notes = "Delete profile request"
        };

        _context.ProfileApprovalRequests.Add(request);
        await _context.SaveChangesAsync();
        await LogAuditAsync(
            action: "ProfileRequestDeleted",
            entityType: nameof(ProfileApprovalRequest),
            entityId: request.Id.ToString(),
            description: $"Submitted profile deletion request for {user.FirstName} {user.LastName}.",
            targetUserId: user.Id,
            notes: request.Notes);

        TempData["StatusMessage"] = "Profile deletion request submitted for approval.";
        return RedirectToAction(nameof(Index));
    }

    [Authorize(Roles = AppRoles.Admin)]
    public async Task<IActionResult> Approvals()
    {
        var pending = await _context.ProfileApprovalRequests
            .Include(x => x.TargetUser)
            .Include(x => x.RequestedByUser)
            .Where(x => x.Status == ApprovalStatus.Pending)
            .OrderByDescending(x => x.CreatedAt)
            .ToListAsync();

        return View(pending);
    }

    [Authorize(Roles = AppRoles.Admin)]
    public async Task<IActionResult> AuditTrail()
    {
        var auditEntries = await _context.AuditTrailEntries
            .Include(x => x.PerformedByUser)
            .Include(x => x.TargetUser)
            .OrderByDescending(x => x.CreatedAt)
            .Take(200)
            .ToListAsync();

        return View(auditEntries);
    }

    public async Task<IActionResult> Details(string id)
    {
        var user = await _context.Users
            .FirstOrDefaultAsync(x => x.Id == id);

        if (user is null)
        {
            return NotFound();
        }

        var accounts = await _context.UserAccounts
            .Where(x => x.OwnerUserId == user.Id)
            .OrderBy(x => x.AccountRoleType)
            .ToListAsync();

        var ledgerEntries = await _context.LedgerEntries
            .Where(x => x.Account.OwnerUserId == user.Id || x.CounterAccount != null && x.CounterAccount.OwnerUserId == user.Id)
            .Include(x => x.Account)
            .Include(x => x.CounterAccount)
            .OrderByDescending(x => x.CreatedAt)
            .ToListAsync();

        var details = new List<UserTransactionHistoryRow>();
        foreach (var entry in ledgerEntries)
        {
            var isDebit = entry.Account.OwnerUserId == user.Id;
            var debitAmount = isDebit ? entry.Amount : 0m;
            var creditAmount = isDebit ? 0m : entry.Amount;
            var balance = entry.RunningBalance;

            details.Add(new UserTransactionHistoryRow
            {
                TransactionDate = entry.CreatedAt,
                ReferenceNumber = entry.ReferenceNumber,
                Narrative = entry.Narrative,
                EntryType = entry.EntryType,
                DebitAmount = debitAmount,
                CreditAmount = creditAmount,
                BalanceAfter = balance
            });
        }

        ViewBag.User = user;
        ViewBag.Accounts = accounts;
        ViewBag.TransactionRows = details;
        return View(user);
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    [Authorize(Roles = AppRoles.Admin)]
    public async Task<IActionResult> RequestPasswordReset(string id)
    {
        var user = await _context.Users.FirstOrDefaultAsync(x => x.Id == id);
        if (user is null)
        {
            return NotFound();
        }

        var request = new ProfileApprovalRequest
        {
            RequestType = ProfileApprovalType.PasswordReset,
            TargetUserId = user.Id,
            FirstName = user.FirstName,
            LastName = user.LastName,
            Email = user.Email ?? string.Empty,
            RequestedByUserId = (await _userManager.GetUserAsync(User))?.Id,
            Status = ApprovalStatus.Pending,
            CreatedAt = DateTime.UtcNow,
            Notes = "Password reset request pending an additional admin approval."
        };

        _context.ProfileApprovalRequests.Add(request);
        await _context.SaveChangesAsync();
        await LogAuditAsync(
            action: "PasswordResetRequest",
            entityType: nameof(ProfileApprovalRequest),
            entityId: request.Id.ToString(),
            description: $"Submitted password reset approval request for {user.FirstName} {user.LastName}.",
            targetUserId: user.Id,
            notes: request.Notes);

        TempData["StatusMessage"] = "Password reset request submitted for approval.";
        return RedirectToAction(nameof(Index));
    }

    [HttpGet]
    [Authorize]
    public async Task<IActionResult> ExportUserTransactions(string id, string format)
    {
        var user = await _context.Users.FirstOrDefaultAsync(x => x.Id == id);
        if (user is null)
        {
            return NotFound();
        }

        var rows = await _context.LedgerEntries
            .Where(x => x.Account.OwnerUserId == user.Id || x.CounterAccount != null && x.CounterAccount.OwnerUserId == user.Id)
            .Include(x => x.Account)
            .Include(x => x.CounterAccount)
            .OrderByDescending(x => x.CreatedAt)
            .ToListAsync();

        var reportRows = rows.Select(entry =>
        {
            var isDebit = entry.Account.OwnerUserId == user.Id;
            return new ReportRow
            {
                Title = "User Ledger",
                Values = new Dictionary<string, string>
                {
                    ["Date"] = entry.CreatedAt.ToString("yyyy-MM-dd"),
                    ["Reference"] = entry.ReferenceNumber,
                    ["Narration"] = entry.Narrative,
                    ["Type"] = entry.EntryType,
                    ["Debit"] = isDebit ? entry.Amount.ToString("N2") : "0.00",
                    ["Credit"] = isDebit ? "0.00" : entry.Amount.ToString("N2"),
                    ["Balance After"] = entry.RunningBalance.ToString("N2")
                }
            };
        }).ToList();

        if (string.Equals(format, "csv", StringComparison.OrdinalIgnoreCase))
        {
            var csv = new ReportExportService().ExportCsv(reportRows);
            return File(csv, "text/csv", $"{user.FirstName}_{user.LastName}_transactions.csv");
        }

        if (string.Equals(format, "excel", StringComparison.OrdinalIgnoreCase))
        {
            var excel = new ReportExportService().ExportExcel(reportRows);
            return File(excel, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", $"{user.FirstName}_{user.LastName}_transactions.xlsx");
        }

        if (string.Equals(format, "pdf", StringComparison.OrdinalIgnoreCase))
        {
            var pdf = new ReportExportService().ExportPdf(reportRows);
            return File(pdf, "application/pdf", $"{user.FirstName}_{user.LastName}_transactions.pdf");
        }

        return BadRequest("Unsupported format.");
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    [Authorize(Roles = AppRoles.Admin)]
    public async Task<IActionResult> Approve(int id, bool approved, string? notes)
    {
        var request = await _context.ProfileApprovalRequests
            .FirstOrDefaultAsync(x => x.Id == id);

        if (request is null)
        {
            return NotFound();
        }

        if (!approved && string.IsNullOrWhiteSpace(notes))
        {
            TempData["ErrorMessage"] = "A rejection comment is required before rejecting a profile request.";
            return RedirectToAction(nameof(Approvals));
        }

        var reviewer = await _userManager.GetUserAsync(User);
        request.ReviewedByUserId = reviewer?.Id;
        request.ReviewedAt = DateTime.UtcNow;
        request.Status = approved ? ApprovalStatus.Approved : ApprovalStatus.Rejected;
        request.Notes = string.IsNullOrWhiteSpace(notes) ? request.Notes : notes;

        if (approved)
        {
            await ApplyApprovedRequestAsync(request);
            await LogAuditAsync(
                action: "ProfileRequestApproved",
                entityType: nameof(ProfileApprovalRequest),
                entityId: request.Id.ToString(),
                description: $"Approved profile request for {request.FirstName} {request.LastName}.",
                targetUserId: request.TargetUserId,
                notes: request.Notes,
                performedByUserId: reviewer?.Id);
        }
        else
        {
            await LogAuditAsync(
                action: "ProfileRequestRejected",
                entityType: nameof(ProfileApprovalRequest),
                entityId: request.Id.ToString(),
                description: $"Rejected profile request for {request.FirstName} {request.LastName}.",
                targetUserId: request.TargetUserId,
                notes: request.Notes,
                performedByUserId: reviewer?.Id);
        }

        await _context.SaveChangesAsync();

        TempData["StatusMessage"] = approved ? "Approval processed and profile changes applied." : "Approval request rejected and returned to the inputter.";
        return RedirectToAction(nameof(Approvals));
    }

    private async Task LogAuditAsync(string action, string entityType, string entityId, string description, string? notes = null, string? targetUserId = null, string? performedByUserId = null)
    {
        var currentUserId = performedByUserId ?? (User?.Identity?.IsAuthenticated == true ? (await _userManager.GetUserAsync(User))?.Id : null);

        _context.AuditTrailEntries.Add(new AuditTrailEntry
        {
            Action = action,
            EntityType = entityType,
            EntityId = entityId,
            Description = description,
            Notes = notes,
            PerformedByUserId = currentUserId,
            TargetUserId = targetUserId,
            CreatedAt = DateTime.UtcNow
        });
    }

    private async Task ApplyApprovedRequestAsync(ProfileApprovalRequest request)
    {
        if (request.RequestType == ProfileApprovalType.Create || request.RequestType == ProfileApprovalType.Edit)
        {
            var user = request.TargetUserId is not null
                ? await _userManager.FindByIdAsync(request.TargetUserId)
                : await _userManager.FindByEmailAsync(request.Email);

            if (user is null)
            {
                user = new ApplicationUser
                {
                    UserName = request.Email,
                    Email = request.Email,
                    FirstName = request.FirstName,
                    LastName = request.LastName,
                    PhoneNumber = request.PhoneNumber,
                    Address = request.Address,
                    City = request.City,
                    Country = request.Country,
                    NationalId = request.NationalId,
                    Department = request.Department,
                    BranchCode = request.BranchCode,
                    Designation = request.Designation,
                    IsActive = true,
                    IsKycComplete = true,
                    EmailConfirmed = true,
                    AccountRoleType = request.AccountRoleType,
                    UserType = request.UserType
                };

                var result = await _userManager.CreateAsync(user, "Password@123");
                if (!result.Succeeded)
                {
                    throw new InvalidOperationException("Failed to create user: " + string.Join(", ", result.Errors.Select(x => x.Description)));
                }

                request.TargetUserId = user.Id;
            }
            else
            {
                user.FirstName = request.FirstName;
                user.LastName = request.LastName;
                user.Email = request.Email;
                user.UserName = request.Email;
                user.PhoneNumber = request.PhoneNumber;
                user.Address = request.Address;
                user.City = request.City;
                user.Country = request.Country;
                user.NationalId = request.NationalId;
                user.Department = request.Department;
                user.BranchCode = request.BranchCode;
                user.Designation = request.Designation;
                user.AccountRoleType = request.AccountRoleType;
                user.UserType = request.UserType;
                user.IsActive = true;

                await _userManager.UpdateAsync(user);
            }

            var assignedRoles = request.RequestedRoles
                .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                .Where(x => !string.IsNullOrWhiteSpace(x))
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .ToList();

            var currentRoles = await _userManager.GetRolesAsync(user);
            if (currentRoles.Count > 0)
            {
                await _userManager.RemoveFromRolesAsync(user, currentRoles);
            }

            if (assignedRoles.Count > 0)
            {
                await _userManager.AddToRolesAsync(user, assignedRoles);
            }

            if (string.IsNullOrWhiteSpace(user.AccountRoleType) && assignedRoles.Count > 0)
            {
                user.AccountRoleType = assignedRoles.First();
                await _userManager.UpdateAsync(user);
            }
        }
        else if (request.RequestType == ProfileApprovalType.Delete && !string.IsNullOrWhiteSpace(request.TargetUserId))
        {
            var user = await _userManager.FindByIdAsync(request.TargetUserId);
            if (user is not null)
            {
                await _userManager.DeleteAsync(user);
            }
        }
        else if (request.RequestType == ProfileApprovalType.PasswordReset && !string.IsNullOrWhiteSpace(request.TargetUserId))
        {
            var user = await _userManager.FindByIdAsync(request.TargetUserId);
            if (user is not null)
            {
                var token = await _userManager.GeneratePasswordResetTokenAsync(user);
                var resetResult = await _userManager.ResetPasswordAsync(user, token, "Password@123");
                if (!resetResult.Succeeded)
                {
                    throw new InvalidOperationException("Failed to reset password: " + string.Join(", ", resetResult.Errors.Select(x => x.Description)));
                }
            }
        }
    }
}
