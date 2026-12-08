using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using TCS.Data;
using TCS.Models.Domain;

namespace TCS.Services;

public static class ApplicationDbInitializer
{
    public static async Task InitializeAsync(IServiceProvider services)
    {
        var dbContext = services.GetRequiredService<ApplicationDbContext>();
        var roleManager = services.GetRequiredService<RoleManager<IdentityRole>>();
        var userManager = services.GetRequiredService<UserManager<ApplicationUser>>();

        await dbContext.Database.MigrateAsync();

        await SeedRolesAsync(roleManager);
        await SeedFunctionCatalogAsync(dbContext);
        await SeedKycFieldsAsync(dbContext);

        var adminEmail = "admin@tcs.local";
        var adminUser = await userManager.FindByEmailAsync(adminEmail);
        if (adminUser is null)
        {
            adminUser = new ApplicationUser
            {
                UserName = adminEmail,
                Email = adminEmail,
                FirstName = "System",
                LastName = "Administrator",
                EmailConfirmed = true,
                NationalId = "0000000000000",
                Department = "Operations",
                Designation = "Platform Administrator",
                IsAdmin = true,
                IsActive = true,
                IsKycComplete = true
            };

            var createAdminResult = await userManager.CreateAsync(adminUser, "Admin@123");
            if (!createAdminResult.Succeeded)
            {
                throw new InvalidOperationException("Failed to seed admin user: " + string.Join(", ", createAdminResult.Errors.Select(x => x.Description)));
            }
        }

        if (!await userManager.IsInRoleAsync(adminUser, AppRoles.Admin))
        {
            await userManager.AddToRoleAsync(adminUser, AppRoles.Admin);
        }

        await SeedAccountingRoleAccountsAsync(userManager, dbContext);
    }

    private static async Task SeedRolesAsync(RoleManager<IdentityRole> roleManager)
    {
        foreach (var roleName in AppRoles.AllRoles)
        {
            if (!await roleManager.RoleExistsAsync(roleName))
            {
                await roleManager.CreateAsync(new IdentityRole(roleName));
            }
        }
    }

    private static async Task SeedAccountingRoleAccountsAsync(UserManager<ApplicationUser> userManager, ApplicationDbContext dbContext)
    {
        var demoUsers = new[]
        {
            new { Email = "cashier1@tcs.local", FirstName = "Cashier", LastName = "One", Role = AppRoles.Cashier, AccountRoleType = AccountRoleType.Cashier },
            new { Email = "merchant1@tcs.local", FirstName = "Merchant", LastName = "One", Role = AppRoles.Merchant, AccountRoleType = AccountRoleType.Merchant },
            new { Email = "debtor1@tcs.local", FirstName = "Debtor", LastName = "One", Role = AppRoles.Debtor, AccountRoleType = AccountRoleType.Debtor }
        };

        foreach (var demo in demoUsers)
        {
            var user = await userManager.FindByEmailAsync(demo.Email);
            if (user is null)
            {
                user = new ApplicationUser
                {
                    UserName = demo.Email,
                    Email = demo.Email,
                    FirstName = demo.FirstName,
                    LastName = demo.LastName,
                    EmailConfirmed = true,
                    IsActive = true,
                    IsKycComplete = true,
                    AccountRoleType = demo.AccountRoleType.ToString()
                };

                var result = await userManager.CreateAsync(user, "Password@123");
                if (!result.Succeeded)
                {
                    continue;
                }
            }

            if (!await userManager.IsInRoleAsync(user, demo.Role))
            {
                await userManager.AddToRoleAsync(user, demo.Role);
            }

            var account = await dbContext.UserAccounts.FirstOrDefaultAsync(x => x.OwnerUserId == user.Id && x.AccountRoleType == demo.AccountRoleType);
            if (account is null)
            {
                var generated = new UserAccount
                {
                    AccountNumber = $"{demo.AccountRoleType.ToString().Substring(0, 3).ToUpper()}-{DateTime.UtcNow:yyyyMMdd}-{Random.Shared.Next(1000, 9999)}",
                    AccountName = $"{user.FirstName} {user.LastName} ({demo.AccountRoleType})",
                    AccountRoleType = demo.AccountRoleType,
                    CurrentBalance = demo.AccountRoleType == AccountRoleType.Cashier ? 100000m : 0m,
                    OwnerUserId = user.Id,
                    IsActive = true
                };

                generated.OwnerUserId = user.Id;
                dbContext.UserAccounts.Add(generated);
            }
        }

        await dbContext.SaveChangesAsync();

        var generalLedger = await dbContext.UserAccounts.FirstOrDefaultAsync(x => x.AccountRoleType == AccountRoleType.GeneralLedger);
        if (generalLedger is null)
        {
            generalLedger = new UserAccount
            {
                AccountNumber = "GL-1000",
                AccountName = "General Ledger",
                AccountRoleType = AccountRoleType.GeneralLedger,
                CurrentBalance = 0m,
                IsActive = true
            };

            dbContext.UserAccounts.Add(generalLedger);
            await dbContext.SaveChangesAsync();
        }
    }

    private static async Task SeedFunctionCatalogAsync(ApplicationDbContext dbContext)
    {
        if (await dbContext.ApplicationFunctions.AnyAsync())
        {
            return;
        }

        var functions = new[]
        {
            new ApplicationFunction
            {
                Code = "USER_PROFILE",
                Name = "User Profile Management",
                ControllerName = "UserProfile",
                ActionName = "Index",
                Area = string.Empty,
                Description = "Create and maintain user profiles and KYC data.",
                DefaultViewType = ScreenViewType.Maker,
                IsEnabled = true,
                RoleAccess =
                [
                    new RoleFunctionAccess { RoleName = AppRoles.Admin, CanViewMaker = true, CanViewChecker = true, CanViewApprover = true },
                    new RoleFunctionAccess { RoleName = AppRoles.BranchManager, CanViewMaker = true, CanViewChecker = true, CanViewApprover = false },
                    new RoleFunctionAccess { RoleName = AppRoles.RelationshipOfficer, CanViewMaker = true, CanViewChecker = false, CanViewApprover = false }
                ]
            },
            new ApplicationFunction
            {
                Code = "FACILITY_REQUEST",
                Name = "Facility / Credit Request",
                ControllerName = "FacilityRequest",
                ActionName = "Index",
                Area = string.Empty,
                Description = "Capture customer facility requests from inputter to checker to approver.",
                DefaultViewType = ScreenViewType.Maker,
                IsEnabled = true,
                RoleAccess =
                [
                    new RoleFunctionAccess { RoleName = AppRoles.RelationshipOfficer, CanViewMaker = true, CanViewChecker = true, CanViewApprover = false },
                    new RoleFunctionAccess { RoleName = AppRoles.CreditOfficer, CanViewMaker = false, CanViewChecker = true, CanViewApprover = true },
                    new RoleFunctionAccess { RoleName = AppRoles.Checker, CanViewMaker = false, CanViewChecker = true, CanViewApprover = false },
                    new RoleFunctionAccess { RoleName = AppRoles.Approver, CanViewMaker = false, CanViewChecker = false, CanViewApprover = true }
                ]
            },
            new ApplicationFunction
            {
                Code = "APPROVAL_QUEUE",
                Name = "Approval Queue",
                ControllerName = "ApprovalQueue",
                ActionName = "Index",
                Area = string.Empty,
                Description = "Review all pending maker/checker operations.",
                DefaultViewType = ScreenViewType.Checker,
                IsEnabled = true,
                RoleAccess =
                [
                    new RoleFunctionAccess { RoleName = AppRoles.Admin, CanViewMaker = true, CanViewChecker = true, CanViewApprover = true },
                    new RoleFunctionAccess { RoleName = AppRoles.CreditOfficer, CanViewMaker = false, CanViewChecker = true, CanViewApprover = true },
                    new RoleFunctionAccess { RoleName = AppRoles.Checker, CanViewMaker = false, CanViewChecker = true, CanViewApprover = false },
                    new RoleFunctionAccess { RoleName = AppRoles.Approver, CanViewMaker = false, CanViewChecker = false, CanViewApprover = true }
                ]
            },
            new ApplicationFunction
            {
                Code = "PARAMETERIZATION",
                Name = "System Parameterization",
                ControllerName = "Admin",
                ActionName = "Parameterization",
                Area = string.Empty,
                Description = "Administration for business configuration and screen/field visibility.",
                DefaultViewType = ScreenViewType.Viewer,
                IsEnabled = true,
                RoleAccess =
                [
                    new RoleFunctionAccess { RoleName = AppRoles.Admin, CanViewMaker = true, CanViewChecker = true, CanViewApprover = true }
                ]
            },
            new ApplicationFunction
            {
                Code = "REPORTING",
                Name = "Reports and Export",
                ControllerName = "Reports",
                ActionName = "Index",
                Area = string.Empty,
                Description = "Export reports to PDF, Excel, and CSV.",
                DefaultViewType = ScreenViewType.Viewer,
                IsEnabled = true,
                RoleAccess =
                [
                    new RoleFunctionAccess { RoleName = AppRoles.Admin, CanViewMaker = true, CanViewChecker = true, CanViewApprover = true },
                    new RoleFunctionAccess { RoleName = AppRoles.BranchManager, CanViewMaker = false, CanViewChecker = true, CanViewApprover = true },
                    new RoleFunctionAccess { RoleName = AppRoles.CreditOfficer, CanViewMaker = false, CanViewChecker = true, CanViewApprover = true }
                ]
            }
        };

        await dbContext.ApplicationFunctions.AddRangeAsync(functions);
        await dbContext.SaveChangesAsync();
    }

    private static async Task SeedKycFieldsAsync(ApplicationDbContext dbContext)
    {
        if (await dbContext.KycFieldConfigurations.AnyAsync())
        {
            return;
        }

        var fields = new[]
        {
            new KycFieldConfiguration { FieldName = "FirstName", Label = "First Name", Section = "Basic Identity", DataType = "string", IsRequired = true, IsEnabled = true, ViewType = ScreenViewType.Maker, RoleName = AppRoles.RelationshipOfficer },
            new KycFieldConfiguration { FieldName = "LastName", Label = "Last Name", Section = "Basic Identity", DataType = "string", IsRequired = true, IsEnabled = true, ViewType = ScreenViewType.Maker, RoleName = AppRoles.RelationshipOfficer },
            new KycFieldConfiguration { FieldName = "NationalId", Label = "National ID", Section = "KYC", DataType = "string", IsRequired = true, IsEnabled = true, ViewType = ScreenViewType.Checker, RoleName = AppRoles.Checker },
            new KycFieldConfiguration { FieldName = "DateOfBirth", Label = "Date of Birth", Section = "KYC", DataType = "date", IsRequired = true, IsEnabled = true, ViewType = ScreenViewType.Maker, RoleName = AppRoles.RelationshipOfficer },
            new KycFieldConfiguration { FieldName = "Address", Label = "Residential Address", Section = "KYC", DataType = "string", IsRequired = true, IsEnabled = true, ViewType = ScreenViewType.Maker, RoleName = AppRoles.RelationshipOfficer },
            new KycFieldConfiguration { FieldName = "AnnualIncome", Label = "Annual Income", Section = "Financial Profile", DataType = "decimal", IsRequired = true, IsEnabled = true, ViewType = ScreenViewType.Maker, RoleName = AppRoles.CreditOfficer },
            new KycFieldConfiguration { FieldName = "EmploymentStatus", Label = "Employment Status", Section = "Financial Profile", DataType = "string", IsRequired = false, IsEnabled = true, ViewType = ScreenViewType.Checker, RoleName = AppRoles.Checker },
            new KycFieldConfiguration { FieldName = "RiskRating", Label = "Risk Rating", Section = "Approval", DataType = "string", IsRequired = false, IsEnabled = true, ViewType = ScreenViewType.Approver, RoleName = AppRoles.Approver }
        };

        await dbContext.KycFieldConfigurations.AddRangeAsync(fields);
        await dbContext.SaveChangesAsync();
    }
}
