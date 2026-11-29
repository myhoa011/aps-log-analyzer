"""Test xuất CSV / XLSX (SPEC R8): đúng số dòng, số không bị làm tròn, tách sheet khi quá giới hạn."""

import math

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from aps_log_analyzer.export.naming import range_tag, safe_filename, sheet_title
from aps_log_analyzer.export.tables import export_csv, export_table, export_xlsx


@pytest.fixture
def frame():
    return pd.DataFrame({
        "time": pd.to_datetime(["2026-08-11 13:29:32.389", "2026-08-11 13:29:32.399",
                                "2026-08-11 13:29:42.000"]).astype("datetime64[ms]"),
        "VL1N/V": [382.1751, 7.822129e-05, np.nan],
        "OpState": [50.0, 130.0, 15770338.0],
    })


HEADERS = {"time": "Thời điểm", "VL1N/V": "VL1N (V)", "OpState": "OpState"}


def test_csv_keeps_exact_values(frame, tmp_path):
    p = export_csv(frame, tmp_path / "a.csv", HEADERS)
    raw = p.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # BOM để Excel đọc đúng tiếng Việt
    lines = raw.decode("utf-8-sig").splitlines()
    assert lines[0] == "Thời điểm;VL1N (V);OpState"
    assert lines[1] == "2026-08-11 13:29:32.389;382.1751;50"
    assert lines[2] == "2026-08-11 13:29:32.399;7.822129e-05;130"
    assert lines[3] == "2026-08-11 13:29:42.000;;15770338"
    back = pd.read_csv(p, sep=";", encoding="utf-8-sig")
    assert back["VL1N (V)"].iloc[0] == 382.1751 and back["VL1N (V)"].iloc[1] == 7.822129e-05


def test_xlsx_rows_values_and_info(frame, tmp_path):
    p, n = export_xlsx(frame, tmp_path / "a.xlsx", HEADERS, sheet="APU Stat 10s - APU 1",
                       info={"Thiết bị": "APS-000346"})
    assert n == 1
    wb = load_workbook(p)
    assert wb.sheetnames == ["APU Stat 10s - APU 1", "Thông tin"]
    ws = wb["APU Stat 10s - APU 1"]
    rows = list(ws.values)
    assert rows[0] == ("Thời điểm", "VL1N (V)", "OpState")
    assert len(rows) - 1 == len(frame)
    assert rows[1][1] == 382.1751 and rows[2][1] == 7.822129e-05 and rows[3][1] is None
    assert rows[1][0].microsecond == 389000  # giữ mili giây
    assert ws["A2"].number_format.endswith(".000")
    assert wb["Thông tin"]["B1"].value == "APS-000346"


def test_xlsx_splits_sheets(frame, tmp_path):
    big = pd.concat([frame] * 5, ignore_index=True)  # 15 dòng, giới hạn giả 5 dòng/sheet (4 dữ liệu + tiêu đề)
    p, n = export_xlsx(big, tmp_path / "b.xlsx", HEADERS, sheet="Dữ liệu", max_rows=5)
    assert n == math.ceil(15 / 4)
    wb = load_workbook(p)
    assert wb.sheetnames == ["Dữ liệu", "Dữ liệu (2)", "Dữ liệu (3)", "Dữ liệu (4)"]
    data_rows = sum(ws.max_row - 1 for ws in wb.worksheets)
    assert data_rows == len(big)


def test_export_table_picks_format(frame, tmp_path):
    assert export_table(frame, tmp_path / "x.csv").suffix == ".csv"
    assert export_table(frame, tmp_path / "x").suffix == ".xlsx"


def test_names():
    assert safe_filename('APS-000346_APU Stat 10s: "APU 1"') == "APS-000346_APU Stat 10s- -APU 1"
    assert sheet_title("a/b" * 20, 2).endswith(" (2)") and len(sheet_title("a/b" * 20, 2)) == 31
    lo, hi = pd.Timestamp("2026-08-11 13:27:32"), pd.Timestamp("2026-08-11 13:31:33")
    assert range_tag(lo, hi) == "20260811-1327_20260811-1331" and range_tag(None, hi) == ""
