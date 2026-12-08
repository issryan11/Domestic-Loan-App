using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using TCS.Data;
using TCS.Models.Domain;
using TCS.Services;

namespace TCS.Controllers;

[Authorize]
public class ReportsController : Controller
{
    private readonly ApplicationDbContext _context;
    private readonly IReportExportService _reportExportService;

    public ReportsController(ApplicationDbContext context, IReportExportService reportExportService)
    {
        _context = context;
        _reportExportService = reportExportService;
    }

    public async Task<IActionResult> Index()
    {
        var rows = await GetReportRowsAsync();
        return View(rows);
    }

    [HttpGet]
    public async Task<IActionResult> ExportCsv()
    {
        var rows = await GetReportRowsAsync();
        var fileBytes = _reportExportService.ExportCsv(rows);
        return File(fileBytes, "text/csv", "facility-report.csv");
    }

    [HttpGet]
    public async Task<IActionResult> ExportExcel()
    {
        var rows = await GetReportRowsAsync();
        var fileBytes = _reportExportService.ExportExcel(rows);
        return File(fileBytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "facility-report.xlsx");
    }

    [HttpGet]
    public async Task<IActionResult> ExportPdf()
    {
        var rows = await GetReportRowsAsync();
        var fileBytes = _reportExportService.ExportPdf(rows);
        return File(fileBytes, "application/pdf", "facility-report.pdf");
    }

    private async Task<List<ReportRow>> GetReportRowsAsync()
    {
        var requests = await _context.CreditFacilityRequests
            .Include(x => x.CreatedBy)
            .OrderByDescending(x => x.CreatedAt)
            .Take(50)
            .ToListAsync();

        return requests.Select(x => new ReportRow
        {
            Title = "Facility Requests",
            Values = new Dictionary<string, string>
            {
                ["Reference"] = x.ReferenceNumber,
                ["Customer"] = x.CustomerName,
                ["Product"] = x.ProductType,
                ["Requested Amount"] = x.RequestedAmount.ToString("N2"),
                ["Status"] = x.Status,
                ["Created By"] = x.CreatedBy != null ? x.CreatedBy.FirstName + " " + x.CreatedBy.LastName : string.Empty,
                ["Created At"] = x.CreatedAt.ToString("yyyy-MM-dd")
            }
        }).ToList();
    }
}
