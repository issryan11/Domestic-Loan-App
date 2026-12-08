namespace TCS.Models;

public class DashboardViewModel
{
    public string CurrentUserName { get; set; } = "System";
    public string CurrentUserRole { get; set; } = "User";
    public bool IsAdminDashboard { get; set; }
    public bool IsDebtorDashboard { get; set; }
    public bool IsGeneralDashboard { get; set; }

    public int TotalUsers { get; set; }
    public int ActiveUsers { get; set; }
    public int TotalMerchants { get; set; }
    public int TotalDebtors { get; set; }
    public int TotalCashiers { get; set; }
    public decimal TotalPortalBalance { get; set; }
    public decimal TotalDisbursed { get; set; }
    public decimal TotalRepaid { get; set; }
    public decimal TotalOutstanding { get; set; }
    public int TotalMissedPayments { get; set; }
    public decimal TotalPenalty { get; set; }

    public decimal AmountTaken { get; set; }
    public decimal AmountPaid { get; set; }
    public decimal AmountOutstanding { get; set; }
    public int NumberOfMissedPayments { get; set; }
    public decimal PenaltyAmount { get; set; }
}
