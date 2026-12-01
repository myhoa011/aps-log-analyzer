"""Data table view model. No Qt needed."""

import pandas as pd

from aps_log_analyzer.viewmodels import data_table as vm
from aps_log_analyzer.viewmodels.data_table import TableSelection

SERIAL = "APS-000346"


def test_rows_and_time_filter(loaded_store):
    sel = TableSelection(SERIAL, "APU Stat 10s", "APU 1")
    df, total = sel.rows(loaded_store)
    assert len(df) == total == 9168 + 5814
    sel.lo, sel.hi = pd.Timestamp("2026-08-10"), pd.Timestamp("2026-08-10 23:59:59.999")
    df, total = sel.rows(loaded_store)
    assert len(df) == 9168 and total == 9168 + 5814
    assert vm.count_text(len(df), total) == "9,168 / 14,982 dòng" and vm.count_text(3, 3) == "3 dòng"


def test_no_system_or_store_gives_empty_table(loaded_store):
    assert TableSelection(SERIAL, "APU Stat 10s", "").table(loaded_store).empty
    assert TableSelection(SERIAL, "APU Stat 10s", "APU 1").table(None).empty


def test_headers_have_units(loaded_store, params):
    head, tips = vm.headers(loaded_store.table(SERIAL, "APU Ctrl Trig", "APU 1"), params)
    assert head["time"] == "Thời điểm"
    assert "IdcMax (A)" in head.values()  # the log wrongly says IdcMax/V
    assert all(c in tips for c in head if c != "time")


def test_pick():
    assert vm.pick(["APS Energy", "APU Stat 10s"], vm.DEFAULT_LOG_TYPE) == 1
    assert vm.pick(["APU 1", "APU 2"], "APU 3") == 0  # not present: take the first option
    assert vm.pick([], "x") == -1


def test_export_job(loaded_store, params):
    sel = TableSelection(SERIAL, "APU Stat 10s", "APU 1")
    df, _ = sel.rows(loaded_store)
    head, _ = vm.headers(df, params)
    job = vm.export_job(df, sel, loaded_store, head)
    assert job.sheet == "APU Stat 10s - APU 1" and job.rows == len(df)
    assert job.name == "APS-000346_APU Stat 10s_APU 1_20260810-0000_20260811-1341"  # the 10s table stops at 13:41
    assert job.info["File nguồn"] == "APS-000346_20260810_000000.csv, APS-000346_20260811_000000.csv"
