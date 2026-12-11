"""Excel report writer (Summary + Issues sheets)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from .rules import KIND_LABELS, Issue

HEADERS = ["Project ID", "Project", "Document", "Issue", "Severity", "Detail", "File"]
SEVERITY_FILLS = {
    "high": PatternFill("solid", fgColor="F4CCCC"),
    "medium": PatternFill("solid", fgColor="FFF2CC"),
    "low": PatternFill("solid", fgColor="E8EAED"),
}
HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(bold=True, color="FFFFFF")
DISCLAIMER = "All names are fictional; any resemblance to real entities is coincidental."


def _style_header(sheet, row: int) -> None:
    for cell in sheet[row]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT


def write_report(projects, issues: list[Issue], out_path: Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()

    summary = workbook.active
    summary.title = "Summary"
    summary["A1"] = "Synthetic AEC project audit"
    summary["A1"].font = Font(size=14, bold=True)
    summary.merge_cells("A1:C1")
    facts = [
        ("Generated (UTC)", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")),
        ("Projects scanned", len(projects)),
        ("Documents found", sum(len(project.documents) for project in projects)),
        ("Issues found", len(issues)),
    ]
    for row, (label, value) in enumerate(facts, start=3):
        summary.cell(row, 1, label).font = Font(bold=True)
        summary.cell(row, 2, value)
    for column, text in enumerate(("Issue type", "Count", "Severity"), start=1):
        summary.cell(8, column, text)
    _style_header(summary, 8)
    for offset, (kind, label) in enumerate(KIND_LABELS.items(), start=9):
        summary.cell(offset, 1, label)
        summary.cell(offset, 2, sum(1 for issue in issues if issue.kind == kind))
        summary.cell(offset, 3, next(iter({issue.severity for issue in issues if issue.kind == kind}), "-"))
    summary.merge_cells("A15:G15")
    summary["A15"] = f"Disclaimer: {DISCLAIMER}"
    summary["A15"].font = Font(italic=True, color="666666")
    summary.column_dimensions["A"].width = 30
    summary.column_dimensions["B"].width = 12
    summary.column_dimensions["C"].width = 12

    sheet = workbook.create_sheet("Issues")
    sheet.append(HEADERS)
    _style_header(sheet, 1)
    for issue in sorted(issues, key=lambda item: (item.project_id, item.kind, item.doc, item.file)):
        sheet.append(
            [
                issue.project_id,
                issue.project_name,
                issue.doc,
                KIND_LABELS[issue.kind],
                issue.severity,
                issue.detail,
                issue.file,
            ]
        )
        sheet.cell(sheet.max_row, 5).fill = SEVERITY_FILLS[issue.severity]
    sheet.freeze_panes = "A2"
    if sheet.max_row > 1:
        sheet.auto_filter.ref = sheet.dimensions
    for column, width in zip("ABCDEFG", (12, 26, 11, 28, 11, 62, 52)):
        sheet.column_dimensions[column].width = width

    workbook.save(out_path)
    return out_path
