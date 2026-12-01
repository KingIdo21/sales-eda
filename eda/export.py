from pathlib import Path

import pandas as pd
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="2F5D8A")
HEADER_FONT = Font(color="FFFFFF", bold=True)
STATUS_COLOURS = {"FAIL": "F4CCCC", "CHECK": "FFF2CC", "INFO": "DDE7F0", "PASS": "D9EAD3"}


def write_workbook(path: Path, sheets: dict[str, pd.DataFrame], charts: list[Path]) -> None:
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        for name, frame in sheets.items():
            frame.to_excel(xl, sheet_name=name[:31], index=False)
            _format_sheet(xl.sheets[name[:31]], frame)

        if charts:
            ws = xl.book.create_sheet("charts")
            row = 1
            for png in charts:
                img = XLImage(str(png))
                img.width, img.height = img.width * 0.75, img.height * 0.75
                ws.add_image(img, f"A{row}")
                row += int(img.height / 20) + 2


def _format_sheet(ws, frame: pd.DataFrame) -> None:
    ws.freeze_panes = "A2"
    for cell in ws[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT

    for idx, col in enumerate(frame.columns, start=1):
        sample = frame[col].astype(str).head(200)
        width = max([len(str(col))] + sample.str.len().tolist())
        ws.column_dimensions[get_column_letter(idx)].width = min(width + 2, 60)

        if pd.api.types.is_float_dtype(frame[col]):
            fmt = "0.00" if col.endswith("_pct") else "#,##0.00"
            for (cell,) in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
                cell.number_format = fmt
        elif pd.api.types.is_datetime64_any_dtype(frame[col]):
            for (cell,) in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
                cell.number_format = "yyyy-mm-dd"

    if "status" in frame.columns:
        status_col = list(frame.columns).index("status") + 1
        for (cell,) in ws.iter_rows(min_row=2, min_col=status_col, max_col=status_col):
            colour = STATUS_COLOURS.get(cell.value)
            if colour:
                cell.fill = PatternFill("solid", fgColor=colour)


def write_markdown_summary(path: Path, headline: dict, dq: pd.DataFrame,
                           excluded_rows: int, total_rows: int, notes: list[str]) -> None:
    lines = [
        "# Sales EDA summary",
        "",
        f"Period: {headline['first_date']} to {headline['last_date']}  ",
        f"Rows read: {total_rows:,} | excluded by DQ errors: {excluded_rows:,} "
        f"({excluded_rows / total_rows:.2%})",
        "",
        "## Headline",
        "",
        "| Metric | Value |",
        "|---|---:|",
    ]
    for key in ("net_sales", "gross_margin", "gross_margin_pct", "orders", "customers",
                "avg_order_value", "units", "return_rate_pct"):
        val = headline[key]
        lines.append(f"| {key} | {val:,.2f} |" if isinstance(val, float) else f"| {key} | {val:,} |")

    lines += ["", "## Data quality", "",
              "| Rule | Severity | Status | Rows | Net sales affected |",
              "|---|---|---|---:|---:|"]
    for r in dq.itertuples():
        lines.append(f"| {r.rule} | {r.severity} | {r.status} | {r.failed_rows:,} "
                     f"| {r.net_sales_affected:,.2f} |")

    if notes:
        lines += ["", "## Things worth a look", ""] + [f"- {n}" for n in notes]

    path.write_text("\n".join(lines) + "\n")
