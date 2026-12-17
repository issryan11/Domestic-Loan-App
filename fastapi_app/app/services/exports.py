from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _extract_columns(rows: list[dict[str, str]]) -> list[str]:
    cols: list[str] = []
    for row in rows:
        for key in row.keys():
            if key not in cols:
                cols.append(key)
    return cols or ["Reference", "Customer", "Product", "Requested Amount", "Status", "Date"]


def export_csv(rows: list[dict[str, str]]) -> bytes:
    columns = _extract_columns(rows)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns)
    writer.writeheader()
    for row in rows:
        writer.writerow({c: row.get(c, "") for c in columns})
    return buffer.getvalue().encode("utf-8")


def export_excel(rows: list[dict[str, str]], sheet_title: str = "TCS Sovereign Core") -> bytes:
    columns = _extract_columns(rows)
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]

    header_fill = PatternFill(start_color="0A1E38", end_color="0A1E38", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFD", end_color="F8FAFD", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10, color="0C1B30")
    thin_side = Side(border_style="thin", color="DFE7F3")
    cell_border = Border(bottom=thin_side)

    for col_idx, col_name in enumerate(columns, start=1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")

    for row_idx, row_data in enumerate(rows, start=2):
        for col_idx, col_name in enumerate(columns, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=row_data.get(col_name, ""))
            cell.font = body_font
            cell.border = cell_border
            if row_idx % 2 == 1:
                cell.fill = zebra_fill

    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=12)
        ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 4, 14), 44)

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def export_pdf(
    rows: list[dict[str, str]],
    report_title: str = "TCS Sovereign Microfinance & Treasury Core — Regulatory Extract",
) -> bytes:
    columns = _extract_columns(rows)
    out = io.BytesIO()
    doc = SimpleDocTemplate(
        out,
        pagesize=landscape(A4),
        leftMargin=28,
        rightMargin=28,
        topMargin=28,
        bottomMargin=28,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TcsTitle",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#0A1E38"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "TcsSubtitle",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#62748C"),
        spaceAfter=14,
    )

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story = [
        Paragraph(report_title, title_style),
        Paragraph(
            f"Generated: {stamp} &bull; Currency: GMD &bull; Maker-Checker Audited Extract",
            sub_style,
        ),
    ]

    table_data = [columns]
    if rows:
        for row in rows:
            table_data.append([str(row.get(c, "")) for c in columns])
    else:
        table_data.append(["No records in current reporting window"] + [""] * (len(columns) - 1))

    tbl = Table(table_data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A1E38")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#0C1B30")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFD")]),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#DFE7F3")),
                ("TOPPADDING", (0, 1), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 12))
    doc.build(story)
    return out.getvalue()
