"""Data store: merges files and days; reports broken files; never touches source files (SPEC R1)."""

import pandas as pd
import pytest

from aps_log_analyzer.data.filenames import scan_folder
from aps_log_analyzer.data.store import UNKNOWN_SERIAL, DataStore


def test_store_concatenates_days(sample_day1, sample_day2):
    s = DataStore()
    s.load([sample_day2, sample_day1])  # load order does not matter
    df = s.table("APS-000346", "APU Stat 10s", "APU 1")
    assert len(df) == 9168 + 5814
    assert df["time"].is_monotonic_increasing
    assert df["time"].iloc[0] == pd.Timestamp("2026-08-10 00:00:00")
    assert s.serials() == ["APS-000346"]
    assert s.systems("APS-000346", "APU Stat 10s") == ["APU 1", "APU 2", "APU 3", "APU 4"]
    assert s.read_total + s.rejected_total == s.data_lines == 56603 + 38825


def test_store_keeps_duplicate_timestamps(sample_day1):
    s = DataStore()
    s.load([sample_day1])
    df = s.table("APS-000346", "APU Stat 10s", "APU 1")
    assert df["time"].duplicated().sum() == 457  # verified on the sample files


def test_store_reports_broken_file(tmp_path):
    bad = tmp_path / "APS-000009_20260101_000000.csv"
    bad.write_bytes(b"")
    missing = tmp_path / "APS-000009_20260102_000000.csv"
    s = DataStore()
    s.load([bad, missing])
    assert len(s.reports) == 2
    assert s.reports[0].parsed is not None and s.reports[0].parsed.data_lines == 0
    assert s.reports[1].parsed is None and "FileNotFoundError" in s.reports[1].error


def test_store_unknown_serial(tmp_path, sample_day1):
    other = tmp_path / "renamed.csv"
    other.write_bytes(sample_day1.read_bytes())
    s = DataStore()
    s.load([other])
    assert s.serials() == [UNKNOWN_SERIAL]


@pytest.mark.samples
def test_load_does_not_touch_source_files(tmp_path):
    """SPEC R1: the app only reads; content and modification time of source files are unchanged after loading."""
    import os
    import shutil
    src = os.path.join(os.path.dirname(__file__), "..", "..", "samples")
    for f in os.listdir(src):
        shutil.copy2(os.path.join(src, f), tmp_path / f)
    before = {p.name: (p.stat().st_mtime_ns, p.stat().st_size) for p in tmp_path.iterdir()}
    files, _ = scan_folder(tmp_path)
    DataStore().load(files)
    after = {p.name: (p.stat().st_mtime_ns, p.stat().st_size) for p in tmp_path.iterdir()}
    assert before == after


def test_store_time_extent_and_columns(sample_day1, sample_day2):
    s = DataStore()
    s.load([sample_day1, sample_day2])
    lo, hi = s.time_extent()
    assert lo == pd.Timestamp("2026-08-10 00:00:00") and hi.strftime("%d/%m %H:%M") == "11/08 13:46"
    lo10, hi10 = s.time_extent("APS-000346", "APU Stat 10s")
    assert lo10 >= lo and hi10 <= hi
    assert s.time_extent("không-có") == (None, None)
    cols = s.columns_by_log_type()
    assert "VL1N" in cols["APU Stat 10s"] and "time" not in cols["APU Stat 10s"]
    assert cols["APU Stat 10s"] == sorted(cols["APU Stat 10s"])
