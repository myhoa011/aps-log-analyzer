"""Export tables to CSV and XLSX.

- Numbers keep their original value, never rounded: CSV writes the shortest text that reads back to the
  same number, XLSX stores floats (Excel keeps 15 significant digits).
- Time columns are written to the millisecond.
- XLSX: at most 1,048,575 data rows per sheet (plus 1 header row = Excel's limit); more rows go to a new sheet.
"""

from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from aps_log_analyzer.export.naming import sheet_title

EXCEL_MAX_ROWS = 1_048_576
CSV_SEP = ";"  # same as the original log; decimal point is '.'
TIME_FMT_EXCEL = "dd/mm/yyyy hh:mm:ss.000"


def _number_text(v: float) -> str:
    if math.isnan(v):
        return ""
    if v.is_integer() and abs(v) < 1e15:
        return str(int(v))
    return repr(v)  # shortest text that reads back exactly, e.g. 382.1751, 7.822129e-05


def _text_column(s: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(s):
        out = pd.Series(np.datetime_as_string(s.to_numpy().astype("datetime64[ms]"), unit="ms"), index=s.index)
        return out.str.replace("T", " ", regex=False).where(s.notna(), "")
    if pd.api.types.is_float_dtype(s):
        return s.map(_number_text)
    return s.astype(object).where(s.notna(), "").astype(str)


def export_csv(df: pd.DataFrame, path: str | Path, headers: dict[str, str] | None = None) -> Path:
    """Write UTF-8 CSV (with BOM so Excel reads Vietnamese correctly), ';' separator, '.' decimal point."""
    path = Path(path)
    headers = headers or {}
    out = pd.DataFrame({headers.get(c, str(c)): _text_column(df[c]) for c in df.columns})
    out.to_csv(path, sep=CSV_SEP, index=False, encoding="utf-8-sig", lineterminator="\r\n")
    return path


def _cell_value(v):
    if v is None:
        return None
    if isinstance(v, float):
        return None if math.isnan(v) else v
    if isinstance(v, pd.Timestamp):
        return None if pd.isna(v) else v.to_pydatetime()
    if isinstance(v, (np.floating,)):
        return None if np.isnan(v) else float(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    return v


def export_xlsx(df: pd.DataFrame, path: str | Path, headers: dict[str, str] | None = None,
                sheet: str = "Dữ liệu", info: dict[str, str] | None = None,
                max_rows: int = EXCEL_MAX_ROWS) -> tuple[Path, int]:
    """Write XLSX, splitting sheets past the row limit. info: adds a 'Thông tin' (information) sheet (device, time range…).

    Returns (path, number of data sheets).
    """
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    path = Path(path)
    headers = headers or {}
    cols = list(df.columns)
    titles = [headers.get(c, str(c)) for c in cols]
    is_time = [pd.api.types.is_datetime64_any_dtype(df[c]) for c in cols]
    per_sheet = max_rows - 1
    n_sheets = max(1, math.ceil(len(df) / per_sheet))

    wb = Workbook(write_only=True)
    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor="1F3864")
    # Convert time columns to Python datetimes once (faster than per cell)
    data = []
    for c, t in zip(cols, is_time):
        if t:
            data.append([None if pd.isna(x) else x.to_pydatetime() for x in df[c]])
        else:
            data.append([_cell_value(x) for x in df[c].tolist()])

    for part in range(n_sheets):
        ws = wb.create_sheet(sheet_title(sheet, part + 1))
        ws.freeze_panes = "B2"
        for i, (title, t) in enumerate(zip(titles, is_time), 1):
            ws.column_dimensions[get_column_letter(i)].width = 24 if t else max(10, min(30, len(title) + 2))
        head = []
        for title in titles:
            cell = WriteOnlyCell(ws, value=title)
            cell.font, cell.fill = head_font, head_fill
            cell.alignment = Alignment(horizontal="center")
            head.append(cell)
        ws.append(head)
        lo, hi = part * per_sheet, min(len(df), (part + 1) * per_sheet)
        time_idx = [i for i, t in enumerate(is_time) if t]
        for r in range(lo, hi):
            row = [col[r] for col in data]
            for i in time_idx:
                if row[i] is not None:
                    cell = WriteOnlyCell(ws, value=row[i])
                    cell.number_format = TIME_FMT_EXCEL
                    row[i] = cell
            ws.append(row)

    if info:
        ws = wb.create_sheet("Thông tin")
        ws.column_dimensions["A"].width = 22
        ws.column_dimensions["B"].width = 70
        for k, v in info.items():
            ws.append([k, v])
        ws.append(["Thời điểm xuất", datetime.now().strftime("%d/%m/%Y %H:%M:%S")])
    wb.save(path)
    return path, n_sheets


def export_table(df: pd.DataFrame, path: str | Path, headers: dict[str, str] | None = None,
                 sheet: str = "Dữ liệu", info: dict[str, str] | None = None) -> Path:
    """Pick the format from the file extension (.csv or .xlsx)."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        return export_csv(df, path, headers)
    if path.suffix.lower() != ".xlsx":
        path = path.with_suffix(".xlsx")
    return export_xlsx(df, path, headers, sheet, info)[0]
