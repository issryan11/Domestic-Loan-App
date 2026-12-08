using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using System.Diagnostics;
using TCS.Data;
using TCS.Models;
using TCS.Models.Domain;

namespace TCS.Controllers
{
    public class HomeController : Controller
    {
        private readonly ApplicationDbContext _context;
        private readonly UserManager<ApplicationUser> _userManager;

        public HomeController(ApplicationDbContext context, UserManager<ApplicationUser> userManager)
        {
            _context = context;
            _userManager = userManager;
        }

        public async Task<IActionResult> Index()
        {
            var model = new DashboardViewModel();
            var currentUser = await _userManager.GetUserAsync(User);

            model.TotalUsers = await _context.Users.CountAsync();
            model.ActiveUsers = await _context.Users.CountAsync(x => x.IsActive);
            model.TotalMerchants = await _context.Users.CountAsync(x => x.AccountRoleType == AppRoles.Merchant || x.AccountRoleType == AppRoles.Debtor);
            model.TotalDebtors = await _context.Users.CountAsync(x => x.AccountRoleType == AppRoles.Merchant || x.AccountRoleType == AppRoles.Debtor);
            model.TotalCashiers = await _context.Users.CountAsync(x => x.AccountRoleType == AppRoles.Cashier);
            model.TotalPortalBalance = await _context.UserAccounts.SumAsync(x => (decimal?)x.CurrentBalance) ?? 0m;
            model.TotalDisbursed = await _context.LedgerEntries
                .Where(x => x.EntryType == "MERCHANT_FUNDING_CREDIT" || x.EntryType == "CASHIER_TOPUP")
                .SumAsync(x => (decimal?)x.Amount) ?? 0m;
            model.TotalRepaid = await _context.LedgerEntries
                .Where(x => x.EntryType == "DEBT_REPAYMENT_DEBIT")
                .SumAsync(x => (decimal?)x.Amount) ?? 0m;
            model.TotalOutstanding = Math.Max(0m, model.TotalDisbursed - model.TotalRepaid);
            model.TotalMissedPayments = await _context.UserAccounts.SumAsync(x => (int?)x.MissedPaymentsCount) ?? 0;
            model.TotalPenalty = await _context.UserAccounts.SumAsync(x => (decimal?)x.PenaltyAmount) ?? 0m;

            if (currentUser is not null)
            {
                var roleNames = await _userManager.GetRolesAsync(currentUser);
                model.CurrentUserName = currentUser.FirstName + " " + currentUser.LastName;
                model.CurrentUserRole = roleNames.FirstOrDefault() ?? currentUser.AccountRoleType ?? "User";

                if (roleNames.Contains(AppRoles.Debtor) || roleNames.Contains(AppRoles.Merchant) ||
                    string.Equals(currentUser.AccountRoleType, AppRoles.Debtor, StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(currentUser.AccountRoleType, AppRoles.Merchant, StringComparison.OrdinalIgnoreCase))
                {
                    var debtorAccount = await _context.UserAccounts
                        .FirstOrDefaultAsync(x => x.OwnerUserId == currentUser.Id &&
                            (x.AccountRoleType == AccountRoleType.Merchant || x.AccountRoleType == AccountRoleType.Debtor));

                    var debtorFunding = debtorAccount?.FundingAmount ?? 0m;
                    var debtorPaid = await _context.LedgerEntries
                        .Where(x => x.Account.OwnerUserId == currentUser.Id &&
                            (x.Account.AccountRoleType == AccountRoleType.Merchant || x.Account.AccountRoleType == AccountRoleType.Debtor) &&
                            x.EntryType == "DEBT_REPAYMENT_DEBIT")
                        .SumAsync(x => (decimal?)x.Amount) ?? 0m;

                    model.AmountTaken = debtorFunding > 0 ? debtorFunding : Math.Max(0m, Math.Abs(debtorAccount?.CurrentBalance ?? 0m));
                    model.AmountPaid = debtorPaid;
                    model.AmountOutstanding = Math.Max(0m, model.AmountTaken - model.AmountPaid);
                    model.NumberOfMissedPayments = debtorAccount?.MissedPaymentsCount ?? 0;
                    model.PenaltyAmount = debtorAccount?.PenaltyAmount ?? (model.NumberOfMissedPayments > 0 ? model.AmountOutstanding * 0.05m * model.NumberOfMissedPayments : 0m);
                    model.IsDebtorDashboard = true;
                }
                else if (roleNames.Contains(AppRoles.Admin) || string.Equals(currentUser.AccountRoleType, AppRoles.Admin, StringComparison.OrdinalIgnoreCase))
                {
                    model.IsAdminDashboard = true;
                }
                else
                {
                    model.IsGeneralDashboard = true;
                }
            }
            else
            {
                model.IsGeneralDashboard = true;
            }

            return View(model);
        }

        public IActionResult Privacy()
        {
            return View();
        }

        [ResponseCache(Duration = 0, Location = ResponseCacheLocation.None, NoStore = true)]
        public IActionResult Error()
        {
            return View(new ErrorViewModel { RequestId = Activity.Current?.Id ?? HttpContext.TraceIdentifier });
        }
    }
}
