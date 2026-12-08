using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using TCS.Data;
using TCS.Models.Domain;
using TCS.Services;

namespace TCS.Controllers;

[Authorize]
public class AccountingController : Controller
{
    private readonly ApplicationDbContext _context;
    private readonly IAccountingService _accountingService;
    private readonly UserManager<ApplicationUser> _userManager;

    public AccountingController(ApplicationDbContext context, IAccountingService accountingService, UserManager<ApplicationUser> userManager)
    {
        _context = context;
        _accountingService = accountingService;
        _userManager = userManager;
    }

    public async Task<IActionResult> Index()
    {
        var accounts = await _accountingService.GetAllAccountsAsync();
        return View(accounts);
    }

    public async Task<IActionResult> Funding()
    {
        var cashierAccounts = await _context.UserAccounts
            .Include(x => x.OwnerUser)
            .Where(x => x.AccountRoleType == AccountRoleType.Cashier && x.OwnerUser != null)
            .OrderBy(x => x.OwnerUser!.FirstName)
            .Select(x => new UserBalanceOption
            {
                UserId = x.OwnerUserId ?? string.Empty,
                FullName = x.OwnerUser != null ? $"{x.OwnerUser.FirstName} {x.OwnerUser.LastName}" : "Cashier",
                CurrentBalance = x.CurrentBalance
            })
            .ToListAsync();

        var merchantAccounts = await _context.UserAccounts
            .Include(x => x.OwnerUser)
            .Where(x => (x.AccountRoleType == AccountRoleType.Merchant || x.AccountRoleType == AccountRoleType.Debtor) && x.OwnerUser != null)
            .OrderBy(x => x.OwnerUser!.FirstName)
            .Select(x => new UserBalanceOption
            {
                UserId = x.OwnerUserId ?? string.Empty,
                FullName = x.OwnerUser != null ? $"{x.OwnerUser.FirstName} {x.OwnerUser.LastName}" : "Merchant",
                CurrentBalance = x.CurrentBalance
            })
            .ToListAsync();

        ViewBag.CashierAccounts = cashierAccounts;
        ViewBag.MerchantAccounts = merchantAccounts;
        return View();
    }

    public async Task<IActionResult> PaymentSchedules()
    {
        var paymentSchedules = await _context.PaymentSchedules
            .Include(x => x.CashierUser)
            .Include(x => x.MerchantUser)
            .Include(x => x.Documents)
            .OrderByDescending(x => x.CreatedAt)
            .ToListAsync();

        return View(paymentSchedules);
    }

    public async Task<IActionResult> Repayment()
    {
        var debtorAccounts = await _context.UserAccounts
            .Include(x => x.OwnerUser)
            .Where(x => (x.AccountRoleType == AccountRoleType.Merchant || x.AccountRoleType == AccountRoleType.Debtor) && x.OwnerUser != null)
            .OrderBy(x => x.OwnerUser!.FirstName)
            .Select(x => new UserBalanceOption
            {
                UserId = x.OwnerUserId ?? string.Empty,
                FullName = x.OwnerUser != null ? $"{x.OwnerUser.FirstName} {x.OwnerUser.LastName}" : "Debtor",
                CurrentBalance = x.CurrentBalance
            })
            .ToListAsync();

        var cashierAccounts = await _context.UserAccounts
            .Include(x => x.OwnerUser)
            .Where(x => x.AccountRoleType == AccountRoleType.Cashier && x.OwnerUser != null)
            .OrderBy(x => x.OwnerUser!.FirstName)
            .Select(x => new UserBalanceOption
            {
                UserId = x.OwnerUserId ?? string.Empty,
                FullName = x.OwnerUser != null ? $"{x.OwnerUser.FirstName} {x.OwnerUser.LastName}" : "Cashier",
                CurrentBalance = x.CurrentBalance
            })
            .ToListAsync();

        ViewBag.DebtorAccounts = debtorAccounts;
        ViewBag.CashierAccounts = cashierAccounts;
        return View();
    }

    public async Task<IActionResult> Ledger()
    {
        var entries = await _accountingService.GetLedgerEntriesAsync();
        return View(entries);
    }

    public async Task<IActionResult> TransactionDetails(int id)
    {
        var entry = await _context.LedgerEntries
            .Include(x => x.Account)
                .ThenInclude(x => x.OwnerUser)
            .Include(x => x.CounterAccount)
                .ThenInclude(x => x.OwnerUser)
            .Include(x => x.CreatedByUser)
            .FirstOrDefaultAsync(x => x.Id == id);

        if (entry is null)
        {
            return NotFound();
        }

        return View(entry);
    }

    [Authorize(Roles = AppRoles.Admin + "," + AppRoles.Approver + "," + AppRoles.Checker + "," + AppRoles.BranchManager)]
    public async Task<IActionResult> TransactionApprovals()
    {
        var pending = await _context.TransactionApprovalRequests
            .Include(x => x.LedgerEntry)
                .ThenInclude(x => x.Account)
            .Include(x => x.LedgerEntry)
                .ThenInclude(x => x.CounterAccount)
            .Include(x => x.RequestedByUser)
            .Where(x => x.Status == ApprovalStatus.Pending)
            .OrderByDescending(x => x.CreatedAt)
            .ToListAsync();

        return View(pending);
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> RequestTransactionEdit(int id, decimal amount, string? narrative, string? referenceNumber)
    {
        var entry = await _context.LedgerEntries
            .Include(x => x.Account)
            .Include(x => x.CounterAccount)
            .FirstOrDefaultAsync(x => x.Id == id);

        if (entry is null)
        {
            return NotFound();
        }

        var currentUser = await _userManager.GetUserAsync(User);
        var requestedCashierUserId = entry.Account?.OwnerUserId ?? entry.CounterAccount?.OwnerUserId ?? string.Empty;
        var requestedBeneficiaryUserId = entry.CounterAccount?.OwnerUserId ?? entry.Account?.OwnerUserId ?? string.Empty;

        var request = new TransactionApprovalRequest
        {
            LedgerEntryId = entry.Id,
            ApprovalType = TransactionApprovalType.Edit,
            RequestedAmount = amount,
            RequestedNarrative = string.IsNullOrWhiteSpace(narrative) ? entry.Narrative : narrative,
            RequestedReferenceNumber = string.IsNullOrWhiteSpace(referenceNumber) ? entry.ReferenceNumber : referenceNumber,
            RequestedByUserId = currentUser?.Id,
            RequestedCashierUserId = requestedCashierUserId,
            RequestedBeneficiaryUserId = requestedBeneficiaryUserId,
            Status = ApprovalStatus.Pending,
            Notes = "Pending approval for transaction edit request."
        };

        _context.TransactionApprovalRequests.Add(request);
        await _context.SaveChangesAsync();

        TempData["StatusMessage"] = "Transaction edit request submitted for approval.";
        return RedirectToAction(nameof(TransactionDetails), new { id });
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> RequestTransactionReversal(int id, string? notes)
    {
        var entry = await _context.LedgerEntries
            .Include(x => x.Account)
            .Include(x => x.CounterAccount)
            .FirstOrDefaultAsync(x => x.Id == id);

        if (entry is null)
        {
            return NotFound();
        }

        var currentUser = await _userManager.GetUserAsync(User);
        var requestedCashierUserId = entry.Account?.OwnerUserId ?? entry.CounterAccount?.OwnerUserId ?? string.Empty;
        var requestedBeneficiaryUserId = entry.CounterAccount?.OwnerUserId ?? entry.Account?.OwnerUserId ?? string.Empty;

        var request = new TransactionApprovalRequest
        {
            LedgerEntryId = entry.Id,
            ApprovalType = TransactionApprovalType.Reverse,
            RequestedAmount = entry.Amount,
            RequestedNarrative = $"Reversal requested for {entry.ReferenceNumber}",
            RequestedReferenceNumber = $"{entry.ReferenceNumber}-REV",
            RequestedByUserId = currentUser?.Id,
            RequestedCashierUserId = requestedCashierUserId,
            RequestedBeneficiaryUserId = requestedBeneficiaryUserId,
            Status = ApprovalStatus.Pending,
            Notes = string.IsNullOrWhiteSpace(notes) ? "Pending approval for transaction reversal." : notes
        };

        _context.TransactionApprovalRequests.Add(request);
        await _context.SaveChangesAsync();

        TempData["StatusMessage"] = "Transaction reversal request submitted for approval.";
        return RedirectToAction(nameof(TransactionDetails), new { id });
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    [Authorize(Roles = AppRoles.Admin + "," + AppRoles.Approver + "," + AppRoles.Checker + "," + AppRoles.BranchManager)]
    public async Task<IActionResult> ApproveTransaction(int id, bool approved, string? notes)
    {
        var request = await _context.TransactionApprovalRequests
            .Include(x => x.LedgerEntry)
                .ThenInclude(x => x.Account)
            .Include(x => x.LedgerEntry)
                .ThenInclude(x => x.CounterAccount)
            .FirstOrDefaultAsync(x => x.Id == id);

        if (request is null)
        {
            return NotFound();
        }

        if (!approved && string.IsNullOrWhiteSpace(notes))
        {
            TempData["ErrorMessage"] = "A rejection comment is required before rejecting a transaction request.";
            return RedirectToAction(nameof(TransactionApprovals));
        }

        var reviewer = await _userManager.GetUserAsync(User);
        request.ReviewedByUserId = reviewer?.Id;
        request.ReviewedAt = DateTime.UtcNow;
        request.Status = approved ? ApprovalStatus.Approved : ApprovalStatus.Rejected;
        request.Notes = string.IsNullOrWhiteSpace(notes) ? request.Notes : notes;

        if (approved)
        {
            if (request.ApprovalType == TransactionApprovalType.Create)
            {
                var createdByUserId = request.RequestedByUserId ?? reviewer?.Id ?? string.Empty;
                if (string.Equals(request.RequestedEntryType, "Funding", StringComparison.OrdinalIgnoreCase) &&
                    !string.IsNullOrWhiteSpace(request.RequestedCashierUserId) &&
                    !string.IsNullOrWhiteSpace(request.RequestedBeneficiaryUserId))
                {
                    await _accountingService.FundMerchantAccountAsync(
                        request.RequestedCashierUserId,
                        request.RequestedBeneficiaryUserId,
                        request.RequestedAmount,
                        request.RequestedReferenceNumber,
                        request.RequestedNarrative);
                }
                else if (string.Equals(request.RequestedEntryType, "Repayment", StringComparison.OrdinalIgnoreCase) &&
                         !string.IsNullOrWhiteSpace(request.RequestedCashierUserId) &&
                         !string.IsNullOrWhiteSpace(request.RequestedBeneficiaryUserId))
                {
                    await _accountingService.RecordDebtRepaymentAsync(
                        request.RequestedBeneficiaryUserId,
                        request.RequestedCashierUserId,
                        request.RequestedAmount,
                        request.RequestedReferenceNumber,
                        request.RequestedNarrative);
                }

                var createdEntry = await _context.LedgerEntries
                    .Where(x => x.ReferenceNumber == request.RequestedReferenceNumber)
                    .OrderBy(x => x.Id)
                    .FirstOrDefaultAsync();

                request.LedgerEntryId = createdEntry?.Id;
            }
            else if (request.ApprovalType == TransactionApprovalType.Edit)
            {
                if (request.LedgerEntry is null)
                {
                    TempData["ErrorMessage"] = "The ledger entry could not be located for approval.";
                    return RedirectToAction(nameof(TransactionApprovals));
                }

                request.LedgerEntry.Amount = request.RequestedAmount;
                request.LedgerEntry.Narrative = request.RequestedNarrative;
                request.LedgerEntry.ReferenceNumber = request.RequestedReferenceNumber;
            }
            else
            {
                var ledgerEntry = request.LedgerEntry;
                if (ledgerEntry is null)
                {
                    TempData["ErrorMessage"] = "The ledger entry could not be located for approval.";
                    return RedirectToAction(nameof(TransactionApprovals));
                }

                var matchingReference = ledgerEntry.ReferenceNumber;
                var relatedEntries = await _context.LedgerEntries
                    .Include(x => x.Account)
                    .Include(x => x.CounterAccount)
                    .Where(x => x.ReferenceNumber == matchingReference)
                    .ToListAsync();

                if (relatedEntries.Count == 0)
                {
                    relatedEntries.Add(ledgerEntry);
                }

                foreach (var entry in relatedEntries)
                {
                    var reversalAccount = entry.Account;
                    var reversalCounterAccount = entry.CounterAccount;
                    var isDebitEntry = entry.EntryType.Contains("DEBIT", StringComparison.OrdinalIgnoreCase);
                    var reversalEntry = new LedgerEntry
                    {
                        AccountId = entry.AccountId,
                        CounterAccountId = entry.CounterAccountId,
                        EntryType = isDebitEntry ? "REVERSAL_CREDIT" : "REVERSAL_DEBIT",
                        Amount = entry.Amount,
                        Narrative = $"Approved reversal for {entry.ReferenceNumber}",
                        ReferenceNumber = $"{entry.ReferenceNumber}-REV",
                        CreatedByUserId = reviewer?.Id,
                        CreatedAt = DateTime.UtcNow
                    };

                    if (reversalAccount is not null)
                    {
                        reversalAccount.CurrentBalance += isDebitEntry ? entry.Amount : -entry.Amount;
                    }

                    if (reversalCounterAccount is not null && !isDebitEntry)
                    {
                        reversalCounterAccount.CurrentBalance += entry.Amount;
                    }

                    _context.LedgerEntries.Add(reversalEntry);
                }
            }
        }

        await _context.SaveChangesAsync();

        TempData["StatusMessage"] = approved
            ? "Transaction request approved and applied."
            : "Transaction request rejected and returned to the inputter.";

        return RedirectToAction(nameof(TransactionApprovals));
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> FundMerchant(string cashierUserId, string merchantUserId, decimal amount, string referenceNumber, string narrative,
        DateTime repaymentStartDate, DateTime repaymentEndDate, PaymentScheduleType paymentScheduleType, int installmentCount = 1,
        IFormFile[]? attachments = null)
    {
        var cashier = await _context.Users.FirstOrDefaultAsync(x => x.Id == cashierUserId);
        var merchant = await _context.Users.FirstOrDefaultAsync(x => x.Id == merchantUserId);
        var normalizedReference = await GetOrGenerateReferenceNumberAsync(referenceNumber);

        if (cashier is null || merchant is null)
        {
            TempData["ErrorMessage"] = "Cashier and merchant users are required.";
            return RedirectToAction(nameof(Index));
        }

        if (repaymentEndDate < repaymentStartDate)
        {
            TempData["ErrorMessage"] = "Repayment end date must be on or after the start date.";
            return RedirectToAction(nameof(Funding));
        }

        var allowedExtensions = new[] { ".pdf", ".doc", ".docx" };
        if (attachments is not null)
        {
            var invalidAttachment = attachments.FirstOrDefault(file =>
                file is null || file.Length == 0 || !allowedExtensions.Contains(Path.GetExtension(file.FileName).ToLowerInvariant()));

            if (invalidAttachment is not null)
            {
                TempData["ErrorMessage"] = "Only PDF, DOC, and DOCX files are allowed for funding documents.";
                return RedirectToAction(nameof(Funding));
            }
        }

        var currentUser = await _userManager.GetUserAsync(User);
        var approvalRequest = new TransactionApprovalRequest
        {
            ApprovalType = TransactionApprovalType.Create,
            RequestedByUserId = currentUser?.Id,
            RequestedCashierUserId = cashierUserId,
            RequestedBeneficiaryUserId = merchantUserId,
            RequestedEntryType = "Funding",
            RequestedAmount = amount,
            RequestedNarrative = string.IsNullOrWhiteSpace(narrative) ? "Funding request pending approval" : narrative,
            RequestedReferenceNumber = normalizedReference,
            Status = ApprovalStatus.Pending,
            Notes = "Pending approval for funding request."
        };

        _context.TransactionApprovalRequests.Add(approvalRequest);
        await _context.SaveChangesAsync();

        var uploadRoot = Path.Combine(Directory.GetCurrentDirectory(), "wwwroot", "uploads", "funding");
        Directory.CreateDirectory(uploadRoot);

        var schedule = new PaymentSchedule
        {
            FundingReferenceNumber = normalizedReference,
            CashierUserId = cashierUserId,
            MerchantUserId = merchantUserId,
            RepaymentStartDate = repaymentStartDate,
            RepaymentEndDate = repaymentEndDate,
            ScheduleType = paymentScheduleType,
            InstallmentCount = installmentCount > 0 ? installmentCount : 1,
            Notes = string.IsNullOrWhiteSpace(narrative) ? "Funding captured" : narrative,
            IsActive = true,
            CreatedAt = DateTime.UtcNow
        };

        _context.PaymentSchedules.Add(schedule);
        await _context.SaveChangesAsync();

        if (attachments != null)
        {
            foreach (var attachment in attachments.Where(file => file is not null && file.Length > 0))
            {
                var extension = Path.GetExtension(attachment.FileName);
                var storedFileName = $"{Guid.NewGuid():N}{extension}";
                var filePath = Path.Combine(uploadRoot, storedFileName);

                await using (var stream = System.IO.File.Create(filePath))
                {
                    await attachment.CopyToAsync(stream);
                }

                _context.FundingDocuments.Add(new FundingDocument
                {
                    FundingScheduleId = schedule.Id,
                    FileName = attachment.FileName,
                    StoredFileName = storedFileName,
                    ContentType = attachment.ContentType,
                    FileSize = attachment.Length,
                    CreatedAt = DateTime.UtcNow
                });
            }

            await _context.SaveChangesAsync();
        }

        TempData["StatusMessage"] = "Funding request submitted for approval and the repayment schedule was saved.";
        return RedirectToAction(nameof(Index));
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> RecordRepayment(string debtorUserId, string cashierUserId, decimal amount, string referenceNumber, string narrative)
    {
        var debtor = await _context.Users.FirstOrDefaultAsync(x => x.Id == debtorUserId);
        var cashier = await _context.Users.FirstOrDefaultAsync(x => x.Id == cashierUserId);
        var normalizedReference = await GetOrGenerateReferenceNumberAsync(referenceNumber);

        if (debtor is null || cashier is null)
        {
            TempData["ErrorMessage"] = "Debtor and cashier users are required.";
            return RedirectToAction(nameof(Index));
        }

        var currentUser = await _userManager.GetUserAsync(User);
        var approvalRequest = new TransactionApprovalRequest
        {
            ApprovalType = TransactionApprovalType.Create,
            RequestedByUserId = currentUser?.Id,
            RequestedCashierUserId = cashierUserId,
            RequestedBeneficiaryUserId = debtorUserId,
            RequestedEntryType = "Repayment",
            RequestedAmount = amount,
            RequestedNarrative = string.IsNullOrWhiteSpace(narrative) ? "Repayment request pending approval" : narrative,
            RequestedReferenceNumber = normalizedReference,
            Status = ApprovalStatus.Pending,
            Notes = "Pending approval for repayment request."
        };

        _context.TransactionApprovalRequests.Add(approvalRequest);
        await _context.SaveChangesAsync();

        TempData["StatusMessage"] = "Repayment request submitted for approval.";
        return RedirectToAction(nameof(Index));
    }

    [HttpPost]
    [ValidateAntiForgeryToken]
    public async Task<IActionResult> UpdatePaymentSchedule(int id, PaymentScheduleType scheduleType, DateTime repaymentStartDate, DateTime repaymentEndDate, int installmentCount, string? notes)
    {
        var schedule = await _context.PaymentSchedules.FirstOrDefaultAsync(x => x.Id == id);
        if (schedule is null)
        {
            return NotFound();
        }

        if (repaymentEndDate < repaymentStartDate)
        {
            TempData["ErrorMessage"] = "Repayment end date must be on or after the start date.";
            return RedirectToAction(nameof(PaymentSchedules));
        }

        schedule.ScheduleType = scheduleType;
        schedule.RepaymentStartDate = repaymentStartDate;
        schedule.RepaymentEndDate = repaymentEndDate;
        schedule.InstallmentCount = installmentCount > 0 ? installmentCount : 1;
        schedule.Notes = notes;
        schedule.UpdatedAt = DateTime.UtcNow;

        await _context.SaveChangesAsync();
        TempData["StatusMessage"] = "Payment schedule updated successfully.";
        return RedirectToAction(nameof(PaymentSchedules));
    }

    private async Task<string> GetOrGenerateReferenceNumberAsync(string? referenceNumber)
    {
        if (!string.IsNullOrWhiteSpace(referenceNumber))
        {
            var normalized = referenceNumber.Trim();
            var exists = await _context.LedgerEntries.AnyAsync(x => x.ReferenceNumber == normalized);
            if (!exists)
            {
                return normalized;
            }
        }

        var chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
        string candidate;
        do
        {
            candidate = new string(Enumerable.Range(0, 12)
                .Select(_ => chars[Random.Shared.Next(chars.Length)])
                .ToArray());
        }
        while (await _context.LedgerEntries.AnyAsync(x => x.ReferenceNumber == candidate));

        return candidate;
    }
}
