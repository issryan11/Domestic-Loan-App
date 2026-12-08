using System.Text;
using ClosedXML.Excel;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
using TCS.Models.Domain;

namespace TCS.Services;

public interface IReportExportService
{
    byte[] ExportCsv(IEnumerable<ReportRow> rows);
    byte[] ExportExcel(IEnumerable<ReportRow> rows);
    byte[] ExportPdf(IEnumerable<ReportRow> rows);
}

public class ReportExportService : IReportExportService
{
    public byte[] ExportCsv(IEnumerable<ReportRow> rows)
    {
        var recordList = rows.ToList();
        var columns = GetColumns(recordList);

        var builder = new StringBuilder();
        builder.AppendLine(string.Join(",", columns.Select(EscapeCsv)));

        foreach (var row in recordList)
        {
            var values = columns.Select(c => row.Values.TryGetValue(c, out var value) ? value : string.Empty);
            builder.AppendLine(string.Join(",", values.Select(EscapeCsv)));
        }

        return Encoding.UTF8.GetBytes(builder.ToString());
    }

    public byte[] ExportExcel(IEnumerable<ReportRow> rows)
    {
        var recordList = rows.ToList();
        var columns = GetColumns(recordList);

        using var workbook = new XLWorkbook();
        var worksheet = workbook.Worksheets.Add("Report");

        for (var i = 0; i < columns.Count; i++)
        {
            worksheet.Cell(1, i + 1).Value = columns[i];
        }

        for (var rowIndex = 0; rowIndex < recordList.Count; rowIndex++)
        {
            var row = recordList[rowIndex];
            for (var columnIndex = 0; columnIndex < columns.Count; columnIndex++)
            {
                var key = columns[columnIndex];
                worksheet.Cell(rowIndex + 2, columnIndex + 1).Value = row.Values.TryGetValue(key, out var value) ? value : string.Empty;
            }
        }

        using var stream = new MemoryStream();
        workbook.SaveAs(stream);
        return stream.ToArray();
    }

    public byte[] ExportPdf(IEnumerable<ReportRow> rows)
    {
        var recordList = rows.ToList();
        var columns = GetColumns(recordList);

        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(PageSizes.A4);
                page.Margin(30);
                page.DefaultTextStyle(x => x.FontSize(9));

                page.Content().Table(table =>
                {
                    table.ColumnsDefinition(columnsDefinition =>
                    {
                        foreach (var _ in columns)
                        {
                            columnsDefinition.RelativeColumn();
                        }
                    });

                    table.Header(header =>
                    {
                        foreach (var column in columns)
                        {
                            header.Cell().Background(Colors.Grey.Lighten3).Padding(5).Text(column);
                        }
                    });

                    foreach (var row in recordList)
                    {
                        foreach (var column in columns)
                        {
                            var cellValue = row.Values.TryGetValue(column, out var value) ? value : string.Empty;
                            table.Cell().Padding(5).Text(cellValue);
                        }
                    }
                });
            });
        });

        return document.GeneratePdf();
    }

    private static List<string> GetColumns(List<ReportRow> rows)
    {
        var columns = new List<string>();
        foreach (var row in rows)
        {
            foreach (var key in row.Values.Keys)
            {
                if (!columns.Contains(key, StringComparer.OrdinalIgnoreCase))
                {
                    columns.Add(key);
                }
            }
        }

        return columns;
    }

    private static string EscapeCsv(string value)
    {
        if (string.IsNullOrEmpty(value))
        {
            return string.Empty;
        }

        var escaped = value.Replace("\"", "\"\"");
        return escaped.Contains(',') || escaped.Contains('"') || escaped.Contains('\n')
            ? $"\"{escaped}\""
            : escaped;
    }
}
