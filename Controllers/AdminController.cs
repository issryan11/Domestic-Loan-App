using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using TCS.Data;
using TCS.Models.Domain;

namespace TCS.Controllers;

[Authorize(Roles = AppRoles.Admin)]
public class AdminController : Controller
{
    private readonly ApplicationDbContext _context;
    private readonly RoleManager<IdentityRole> _roleManager;

    public AdminController(ApplicationDbContext context, RoleManager<IdentityRole> roleManager)
    {
        _context = context;
        _roleManager = roleManager;
    }

    public IActionResult Management()
    {
        return View();
    }

    public async Task<IActionResult> Roles()
    {
        var roles = await _roleManager.Roles
            .OrderBy(x => x.Name)
            .ToListAsync();

        return View(roles);
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> CreateRole(string roleName)
    {
        if (string.IsNullOrWhiteSpace(roleName))
        {
            TempData["ErrorMessage"] = "Role name is required.";
            return RedirectToAction(nameof(Roles));
        }

        var trimmed = roleName.Trim();
        if (!await _roleManager.RoleExistsAsync(trimmed))
        {
            await _roleManager.CreateAsync(new IdentityRole(trimmed));
            TempData["StatusMessage"] = $"Role '{trimmed}' created successfully.";
        }
        else
        {
            TempData["ErrorMessage"] = $"Role '{trimmed}' already exists.";
        }

        return RedirectToAction(nameof(Roles));
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> DeleteRole(string id)
    {
        if (string.IsNullOrWhiteSpace(id))
        {
            TempData["ErrorMessage"] = "Role id is required.";
            return RedirectToAction(nameof(Roles));
        }

        var role = await _roleManager.FindByIdAsync(id);
        if (role is null)
        {
            TempData["ErrorMessage"] = "Role was not found.";
            return RedirectToAction(nameof(Roles));
        }

        await _roleManager.DeleteAsync(role);
        TempData["StatusMessage"] = $"Role '{role.Name}' deleted successfully.";
        return RedirectToAction(nameof(Roles));
    }

    public async Task<IActionResult> GeneralLedgerAccounts()
    {
        var accounts = await _context.UserAccounts
            .Where(x => x.AccountRoleType == AccountRoleType.GeneralLedger)
            .OrderBy(x => x.AccountName)
            .ToListAsync();

        return View(accounts);
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> SaveGeneralLedgerAccount(int? id, string accountName, string accountNumber, bool isActive)
    {
        if (string.IsNullOrWhiteSpace(accountName) || string.IsNullOrWhiteSpace(accountNumber))
        {
            TempData["ErrorMessage"] = "Account name and account number are required.";
            return RedirectToAction(nameof(GeneralLedgerAccounts));
        }

        var trimmedName = accountName.Trim();
        var trimmedNumber = accountNumber.Trim();

        var account = id.HasValue
            ? await _context.UserAccounts.FirstOrDefaultAsync(x => x.Id == id.Value && x.AccountRoleType == AccountRoleType.GeneralLedger)
            : null;

        if (account is null)
        {
            account = new UserAccount
            {
                AccountRoleType = AccountRoleType.GeneralLedger,
                AccountNumber = trimmedNumber,
                AccountName = trimmedName,
                CurrentBalance = 0m,
                IsActive = isActive,
                CreatedAt = DateTime.UtcNow
            };
            _context.UserAccounts.Add(account);
            TempData["StatusMessage"] = "General ledger account created successfully.";
        }
        else
        {
            account.AccountName = trimmedName;
            account.AccountNumber = trimmedNumber;
            account.IsActive = isActive;
            TempData["StatusMessage"] = "General ledger account updated successfully.";
        }

        await _context.SaveChangesAsync();
        return RedirectToAction(nameof(GeneralLedgerAccounts));
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> ToggleGeneralLedgerAccount(int id, bool isActive)
    {
        var account = await _context.UserAccounts
            .FirstOrDefaultAsync(x => x.Id == id && x.AccountRoleType == AccountRoleType.GeneralLedger);

        if (account is null)
        {
            TempData["ErrorMessage"] = "General ledger account was not found.";
            return RedirectToAction(nameof(GeneralLedgerAccounts));
        }

        account.IsActive = isActive;
        await _context.SaveChangesAsync();

        TempData["StatusMessage"] = isActive ? "General ledger account enabled." : "General ledger account disabled.";
        return RedirectToAction(nameof(GeneralLedgerAccounts));
    }

    public async Task<IActionResult> Parameterization()
    {
        var fields = await _context.KycFieldConfigurations
            .OrderBy(x => x.Section)
            .ThenBy(x => x.Label)
            .ToListAsync();

        return View(fields);
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> UpdateParameterization(List<KycFieldConfiguration> fields)
    {
        if (fields is null || fields.Count == 0)
        {
            return RedirectToAction(nameof(Parameterization));
        }

        foreach (var field in fields)
        {
            var tracked = await _context.KycFieldConfigurations.FindAsync(field.Id);
            if (tracked is null)
            {
                continue;
            }

            tracked.IsEnabled = field.IsEnabled;
            tracked.IsRequired = field.IsRequired;
            tracked.ViewType = field.ViewType;
            tracked.RoleName = field.RoleName;
        }

        await _context.SaveChangesAsync();
        TempData["StatusMessage"] = "KYC and screen parameterization updated successfully.";
        return RedirectToAction(nameof(Parameterization));
    }
}
