using Microsoft.EntityFrameworkCore;
using TCS.Data;
using TCS.Models.Domain;

namespace TCS.Services;

public interface IAccountingService
{
    Task<UserAccount> EnsureUserAccountAsync(ApplicationUser user, AccountRoleType accountRoleType);
    Task<UserAccount> GetGeneralLedgerAccountAsync();
    Task<UserAccount> FundMerchantAccountAsync(string cashierUserId, string merchantUserId, decimal amount, string referenceNumber, string narrative);
    Task<UserAccount> RecordDebtRepaymentAsync(string debtorUserId, string cashierUserId, decimal amount, string referenceNumber, string narrative);
    Task<List<UserAccount>> GetAllAccountsAsync();
    Task<List<LedgerEntry>> GetLedgerEntriesAsync();
}

public class AccountingService : IAccountingService
{
    private readonly ApplicationDbContext _context;

    public AccountingService(ApplicationDbContext context)
    {
        _context = context;
    }

    public async Task<UserAccount> EnsureUserAccountAsync(ApplicationUser user, AccountRoleType accountRoleType)
    {
        var account = await _context.UserAccounts
            .FirstOrDefaultAsync(x => x.OwnerUserId == user.Id && x.AccountRoleType == accountRoleType);

        if (account is not null)
        {
            user.AccountRoleType = accountRoleType.ToString();
            return account;
        }

        account = new UserAccount
        {
            AccountNumber = $"{accountRoleType.ToString()[..Math.Min(3, accountRoleType.ToString().Length)].ToUpper()}-{DateTime.UtcNow:yyyyMMdd}-{Random.Shared.Next(1000, 9999)}",
            AccountName = $"{user.FirstName} {user.LastName} ({accountRoleType})",
            AccountRoleType = accountRoleType,
            CurrentBalance = 0m,
            OwnerUserId = user.Id,
            IsActive = true
        };

        _context.UserAccounts.Add(account);
        await _context.SaveChangesAsync();

        user.AccountRoleType = accountRoleType.ToString();
        await _context.SaveChangesAsync();

        return account;
    }

    public async Task<UserAccount> GetGeneralLedgerAccountAsync()
    {
        var account = await _context.UserAccounts
            .FirstOrDefaultAsync(x => x.AccountRoleType == AccountRoleType.GeneralLedger);

        if (account is not null)
        {
            return account;
        }

        account = new UserAccount
        {
            AccountNumber = "GL-1000",
            AccountName = "General Ledger",
            AccountRoleType = AccountRoleType.GeneralLedger,
            CurrentBalance = 0m,
            IsActive = true
        };

        _context.UserAccounts.Add(account);
        await _context.SaveChangesAsync();
        return account;
    }

    public async Task<UserAccount> FundMerchantAccountAsync(string cashierUserId, string merchantUserId, decimal amount, string referenceNumber, string narrative)
    {
        if (amount <= 0)
        {
            throw new InvalidOperationException("Funding amount must be positive.");
        }

        var cashier = await _context.Users
            .FirstOrDefaultAsync(x => x.Id == cashierUserId)
            ?? throw new InvalidOperationException("Cashier user not found.");

        var merchant = await _context.Users
            .FirstOrDefaultAsync(x => x.Id == merchantUserId)
            ?? throw new InvalidOperationException("Merchant user not found.");

        var cashierAccount = await _context.UserAccounts.FirstOrDefaultAsync(x => x.OwnerUserId == cashierUserId && x.AccountRoleType == AccountRoleType.Cashier)
            ?? await EnsureUserAccountAsync(cashier, AccountRoleType.Cashier);
        var merchantAccount = await _context.UserAccounts
            .FirstOrDefaultAsync(x => x.OwnerUserId == merchantUserId && (x.AccountRoleType == AccountRoleType.Merchant || x.AccountRoleType == AccountRoleType.Debtor))
            ?? await EnsureUserAccountAsync(merchant, AccountRoleType.Merchant);
        var generalLedger = await GetGeneralLedgerAccountAsync();

        var normalizedReference = await EnsureUniqueReferenceNumberAsync(referenceNumber);

        if (cashierAccount.CurrentBalance < amount)
        {
            throw new InvalidOperationException("Cashier account does not have enough balance to fund the merchant account.");
        }

        var principalAmount = amount;
        cashierAccount.CurrentBalance -= principalAmount;
        merchantAccount.CurrentBalance -= principalAmount;
        merchantAccount.FundingAmount += principalAmount;
        generalLedger.CurrentBalance += principalAmount;

        await AddLedgerEntryAsync(cashierAccount, generalLedger, "CASHIER_FUNDING_DEBIT", principalAmount, normalizedReference, narrative, cashierUserId);
        await AddLedgerEntryAsync(cashierAccount, merchantAccount, "CASHIER_FACILITY_CREDIT", principalAmount, normalizedReference, $"Funding facility for {merchant.FirstName} {merchant.LastName}", cashierUserId);
        await AddLedgerEntryAsync(merchantAccount, generalLedger, "MERCHANT_PRINCIPAL_DEBIT", principalAmount, normalizedReference, narrative, merchantUserId);
        await AddLedgerEntryAsync(generalLedger, cashierAccount, "GENERAL_LEDGER_PRINCIPAL_CREDIT", principalAmount, normalizedReference, $"Principal funding for {merchant.FirstName} {merchant.LastName}", cashierUserId);

        await _context.SaveChangesAsync();
        return merchantAccount;
    }

    public async Task<UserAccount> RecordDebtRepaymentAsync(string debtorUserId, string cashierUserId, decimal amount, string referenceNumber, string narrative)
    {
        if (amount <= 0)
        {
            throw new InvalidOperationException("Repayment amount must be positive.");
        }

        var debtor = await _context.Users
            .FirstOrDefaultAsync(x => x.Id == debtorUserId)
            ?? throw new InvalidOperationException("Debtor or merchant user not found.");

        var cashier = await _context.Users
            .FirstOrDefaultAsync(x => x.Id == cashierUserId)
            ?? throw new InvalidOperationException("Cashier user not found.");

        var debtorAccount = await _context.UserAccounts
            .FirstOrDefaultAsync(x => x.OwnerUserId == debtorUserId && (x.AccountRoleType == AccountRoleType.Merchant || x.AccountRoleType == AccountRoleType.Debtor))
            ?? await EnsureUserAccountAsync(debtor, AccountRoleType.Merchant);
        var cashierAccount = await _context.UserAccounts.FirstOrDefaultAsync(x => x.OwnerUserId == cashierUserId && x.AccountRoleType == AccountRoleType.Cashier)
            ?? await EnsureUserAccountAsync(cashier, AccountRoleType.Cashier);
        var generalLedger = await GetGeneralLedgerAccountAsync();
        var normalizedReference = await EnsureUniqueReferenceNumberAsync(referenceNumber);

        if (debtorAccount.CurrentBalance >= 0)
        {
            throw new InvalidOperationException("The merchant debtor does not have an outstanding balance to repay.");
        }

        if (amount > Math.Abs(debtorAccount.CurrentBalance))
        {
            throw new InvalidOperationException("Repayment amount exceeds the outstanding merchant balance.");
        }

        debtorAccount.CurrentBalance += amount;
        debtorAccount.FundingAmount = Math.Max(0m, debtorAccount.FundingAmount - amount);
        generalLedger.CurrentBalance += amount;
        cashierAccount.CurrentBalance += amount;

        await AddLedgerEntryAsync(debtorAccount, generalLedger, "DEBT_REPAYMENT_DEBIT", amount, normalizedReference, narrative, debtorUserId);
        await AddLedgerEntryAsync(generalLedger, cashierAccount, "GENERAL_LEDGER_CREDIT", amount, normalizedReference, $"Debt repaid to cashier by {debtor.FirstName} {debtor.LastName}", debtorUserId);
        await AddLedgerEntryAsync(cashierAccount, debtorAccount, "CASHIER_TOPUP", amount, normalizedReference, $"Repayment received from {debtor.FirstName} {debtor.LastName}", cashierUserId);

        await _context.SaveChangesAsync();
        return debtorAccount;
    }

    public async Task<List<UserAccount>> GetAllAccountsAsync()
    {
        return await _context.UserAccounts
            .Include(x => x.OwnerUser)
            .OrderBy(x => x.AccountRoleType)
            .ThenBy(x => x.AccountNumber)
            .ToListAsync();
    }

    public async Task<List<LedgerEntry>> GetLedgerEntriesAsync()
    {
        return await _context.LedgerEntries
            .Include(x => x.Account)
            .Include(x => x.CounterAccount)
            .OrderByDescending(x => x.CreatedAt)
            .Take(200)
            .ToListAsync();
    }

    private async Task AddLedgerEntryAsync(
        UserAccount account,
        UserAccount? counterAccount,
        string entryType,
        decimal amount,
        string referenceNumber,
        string narrative,
        string createdByUserId)
    {
        if (account.Id == 0)
        {
            await _context.SaveChangesAsync();
        }

        var entry = new LedgerEntry
        {
            AccountId = account.Id,
            CounterAccountId = counterAccount?.Id,
            EntryType = entryType,
            Amount = amount,
            RunningBalance = account.CurrentBalance,
            Narrative = narrative,
            ReferenceNumber = referenceNumber,
            CreatedByUserId = createdByUserId,
            CreatedAt = DateTime.UtcNow
        };

        _context.LedgerEntries.Add(entry);
    }

    private async Task<string> EnsureUniqueReferenceNumberAsync(string? referenceNumber)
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
