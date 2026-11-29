from datetime import date, datetime

import pandas as pd

from aps_log_analyzer.data.filenames import devices, parse_log_filename, scan_folder, select
from aps_log_analyzer.data.store import UNKNOWN_SERIAL, DataStore


def test_parse_filename():
    i = parse_log_filename("x/APS-000346_20260811_000000.csv")
    assert (i.serial, i.day, i.start) == ("APS-000346", date(2026, 8, 11), datetime(2026, 8, 11))
    i = parse_log_filename("APS-000015_20160707_094844.CSV")
    assert i.start == datetime(2016, 7, 7, 9, 48, 44)


def test_parse_filename_unrecognized():
    for name in ("log.csv", "APS-1_2026081_000000.csv", "APS-1_20261399_000000.csv"):
        assert not parse_log_filename(name).recognized


def test_scan_folder_recursive(tmp_path):
    (tmp_path / "dev1" / "aug").mkdir(parents=True)
    for rel in ("dev1/aug/APS-000001_20260802_000000.csv", "dev1/APS-000001_20260801_000000.csv",
                "APS-000002_20260801_121500.csv", "APS-000002_20260801_000000.csv", "notes.csv", "readme.txt"):
        (tmp_path / rel).write_text("")
    files, unknown = scan_folder(tmp_path)
    assert [f.path.name for f in files] == [
        "APS-000001_20260801_000000.csv", "APS-000001_20260802_000000.csv",
        "APS-000002_20260801_000000.csv", "APS-000002_20260801_121500.csv"]
    assert [p.name for p in unknown] == ["notes.csv"]
    assert devices(files) == {"APS-000001": [date(2026, 8, 1), date(2026, 8, 2)],
                              "APS-000002": [date(2026, 8, 1)]}
    assert len(select(files, "APS-000001", date(2026, 8, 2), date(2026, 8, 31))) == 1


def test_store_concatenates_days(sample_day1, sample_day2):
    s = DataStore()
    s.load([sample_day2, sample_day1])  # thứ tự nạp không quan trọng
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
    assert df["time"].duplicated().sum() == 457  # đã kiểm chứng trên file mẫu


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


def test_load_does_not_touch_source_files(tmp_path):
    """SPEC R1: app chỉ đọc, nội dung và thời gian sửa của file nguồn giữ nguyên sau khi nạp."""
    import os
    import shutil
    src = os.path.join(os.path.dirname(__file__), "..", "samples")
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
