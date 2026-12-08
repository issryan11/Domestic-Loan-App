using Microsoft.AspNetCore.Identity.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore;
using TCS.Models.Domain;

namespace TCS.Data;

public class ApplicationDbContext : IdentityDbContext<ApplicationUser>
{
    public ApplicationDbContext(DbContextOptions<ApplicationDbContext> options) : base(options)
    {
    }

    public DbSet<ApplicationFunction> ApplicationFunctions => Set<ApplicationFunction>();
    public DbSet<RoleFunctionAccess> RoleFunctionAccesses => Set<RoleFunctionAccess>();
    public DbSet<KycFieldConfiguration> KycFieldConfigurations => Set<KycFieldConfiguration>();
    public DbSet<KycProfileValue> KycProfileValues => Set<KycProfileValue>();
    public DbSet<CreditFacilityRequest> CreditFacilityRequests => Set<CreditFacilityRequest>();
    public DbSet<UserAccount> UserAccounts => Set<UserAccount>();
    public DbSet<ProfileApprovalRequest> ProfileApprovalRequests => Set<ProfileApprovalRequest>();
    public DbSet<AuditTrailEntry> AuditTrailEntries => Set<AuditTrailEntry>();
    public DbSet<PaymentSchedule> PaymentSchedules => Set<PaymentSchedule>();
    public DbSet<FundingDocument> FundingDocuments => Set<FundingDocument>();
    public DbSet<TransactionApprovalRequest> TransactionApprovalRequests => Set<TransactionApprovalRequest>();
    public DbSet<LedgerEntry> LedgerEntries => Set<LedgerEntry>();

    protected override void OnModelCreating(ModelBuilder builder)
    {
        base.OnModelCreating(builder);

        builder.Entity<ApplicationFunction>(entity =>
        {
            entity.HasIndex(x => x.Code).IsUnique();
            entity.Property(x => x.Code).HasMaxLength(120);
            entity.Property(x => x.Name).HasMaxLength(200);
        });

        builder.Entity<RoleFunctionAccess>(entity =>
        {
            entity.HasIndex(x => new { x.RoleName, x.ApplicationFunctionId }).IsUnique();
            entity.HasOne(x => x.ApplicationFunction)
                .WithMany(x => x.RoleAccess)
                .HasForeignKey(x => x.ApplicationFunctionId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        builder.Entity<KycFieldConfiguration>(entity =>
        {
            entity.HasIndex(x => x.FieldName).IsUnique();
            entity.Property(x => x.FieldName).HasMaxLength(120);
            entity.Property(x => x.Label).HasMaxLength(150);
        });

        builder.Entity<KycProfileValue>(entity =>
        {
            entity.HasOne(x => x.ApplicationUser)
                .WithMany(x => x.KycProfileValues)
                .HasForeignKey(x => x.ApplicationUserId)
                .OnDelete(DeleteBehavior.Cascade);

            entity.HasOne(x => x.KycFieldConfiguration)
                .WithMany(x => x.ProfileValues)
                .HasForeignKey(x => x.KycFieldConfigurationId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        builder.Entity<CreditFacilityRequest>(entity =>
        {
            entity.HasIndex(x => x.ReferenceNumber).IsUnique();
            entity.Property(x => x.ReferenceNumber).HasMaxLength(50);
            entity.Property(x => x.CustomerName).HasMaxLength(200);
            entity.Property(x => x.ProductType).HasMaxLength(120);
            entity.Property(x => x.Status).HasMaxLength(50);
            entity.Property(x => x.RequestedAmount).HasPrecision(18, 2);
            entity.Property(x => x.ApprovedAmount).HasPrecision(18, 2);

            entity.HasOne(x => x.CreatedBy)
                .WithMany(x => x.CreatedFacilityRequests)
                .HasForeignKey(x => x.CreatedById)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasOne(x => x.ReviewedBy)
                .WithMany(x => x.ReviewedFacilityRequests)
                .HasForeignKey(x => x.ReviewedById)
                .OnDelete(DeleteBehavior.Restrict);
        });

        builder.Entity<UserAccount>(entity =>
        {
            entity.HasIndex(x => x.AccountNumber).IsUnique();
            entity.Property(x => x.AccountNumber).HasMaxLength(50);
            entity.Property(x => x.AccountName).HasMaxLength(200);
            entity.Property(x => x.CurrentBalance).HasPrecision(18, 2);
            entity.Property(x => x.FundingAmount).HasPrecision(18, 2);
            entity.Property(x => x.PenaltyAmount).HasPrecision(18, 2);
            entity.HasMany(x => x.Entries)
                .WithOne(x => x.Account)
                .HasForeignKey(x => x.AccountId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        builder.Entity<ProfileApprovalRequest>(entity =>
        {
            entity.Property(x => x.FirstName).HasMaxLength(120);
            entity.Property(x => x.LastName).HasMaxLength(120);
            entity.Property(x => x.Email).HasMaxLength(200);
            entity.Property(x => x.NationalId).HasMaxLength(40);
            entity.Property(x => x.Department).HasMaxLength(120);
            entity.Property(x => x.BranchCode).HasMaxLength(50);
            entity.Property(x => x.Designation).HasMaxLength(120);
            entity.Property(x => x.AccountRoleType).HasMaxLength(80);
            entity.Property(x => x.RequestedRoles).HasMaxLength(500);

            entity.HasOne(x => x.TargetUser)
                .WithMany()
                .HasForeignKey(x => x.TargetUserId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasOne(x => x.RequestedByUser)
                .WithMany()
                .HasForeignKey(x => x.RequestedByUserId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasOne(x => x.ReviewedByUser)
                .WithMany()
                .HasForeignKey(x => x.ReviewedByUserId)
                .OnDelete(DeleteBehavior.Restrict);
        });

        builder.Entity<AuditTrailEntry>(entity =>
        {
            entity.Property(x => x.Action).HasMaxLength(120);
            entity.Property(x => x.EntityType).HasMaxLength(120);
            entity.Property(x => x.EntityId).HasMaxLength(120);
            entity.Property(x => x.Description).HasMaxLength(500);
            entity.Property(x => x.Notes).HasMaxLength(1000);

            entity.HasOne(x => x.PerformedByUser)
                .WithMany()
                .HasForeignKey(x => x.PerformedByUserId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasOne(x => x.TargetUser)
                .WithMany()
                .HasForeignKey(x => x.TargetUserId)
                .OnDelete(DeleteBehavior.Restrict);
        });

        builder.Entity<PaymentSchedule>(entity =>
        {
            entity.Property(x => x.FundingReferenceNumber).HasMaxLength(120);
            entity.Property(x => x.Notes).HasMaxLength(1000);

            entity.HasOne(x => x.CashierUser)
                .WithMany()
                .HasForeignKey(x => x.CashierUserId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasOne(x => x.MerchantUser)
                .WithMany()
                .HasForeignKey(x => x.MerchantUserId)
                .OnDelete(DeleteBehavior.Restrict);
        });

        builder.Entity<FundingDocument>(entity =>
        {
            entity.Property(x => x.FileName).HasMaxLength(250);
            entity.Property(x => x.StoredFileName).HasMaxLength(250);
            entity.Property(x => x.ContentType).HasMaxLength(120);

            entity.HasOne(x => x.PaymentSchedule)
                .WithMany(x => x.Documents)
                .HasForeignKey(x => x.FundingScheduleId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        builder.Entity<TransactionApprovalRequest>(entity =>
        {
            entity.Property(x => x.RequestedEntryType).HasMaxLength(80);
            entity.Property(x => x.RequestedNarrative).HasMaxLength(500);
            entity.Property(x => x.RequestedReferenceNumber).HasMaxLength(120);
            entity.Property(x => x.Notes).HasMaxLength(1000);
            entity.Property(x => x.RequestedAmount).HasPrecision(18, 2);

            entity.HasOne(x => x.LedgerEntry)
                .WithMany()
                .HasForeignKey(x => x.LedgerEntryId)
                .OnDelete(DeleteBehavior.SetNull);

            entity.HasOne(x => x.RequestedByUser)
                .WithMany()
                .HasForeignKey(x => x.RequestedByUserId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasOne(x => x.ReviewedByUser)
                .WithMany()
                .HasForeignKey(x => x.ReviewedByUserId)
                .OnDelete(DeleteBehavior.Restrict);
        });

        builder.Entity<LedgerEntry>(entity =>
        {
            entity.Property(x => x.Amount).HasPrecision(18, 2);
            entity.Property(x => x.RunningBalance).HasPrecision(18, 2);
            entity.HasOne(x => x.CounterAccount)
                .WithMany()
                .HasForeignKey(x => x.CounterAccountId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasOne(x => x.CreatedByUser)
                .WithMany()
                .HasForeignKey(x => x.CreatedByUserId)
                .OnDelete(DeleteBehavior.SetNull);
        });
    }
}
