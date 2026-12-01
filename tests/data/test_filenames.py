"""Log file names and folder scanning (SPEC R1)."""

from datetime import date, datetime

from aps_log_analyzer.data.filenames import devices, parse_log_filename, scan_folder, select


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
