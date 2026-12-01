import math

import pandas as pd
import pytest

from aps_log_analyzer.data import reader as R
from aps_log_analyzer.data.reader import read_log

# Row counts verified independently on the 2 sample files (SPEC R1, R2)
DAY1 = {
    ("APS Ctrl Trig", "APS"): 104, ("APS Energy", "APS"): 1440, ("APS Stat 60s", "APS"): 1440,
    ("APS Stat Trig", "APS"): 39, ("APS Switching Cycles", "APS"): 8,
    **{("APU Stat 10s", f"APU {i}"): 9168 for i in range(1, 5)},
    **{("APU Energy", f"APU {i}"): 1440 for i in range(1, 5)},
    **{("APU Stat 60s", f"APU {i}"): 1440 for i in range(1, 5)},
    ("APU Ctrl Trig", "APU 1"): 1066, ("APU Ctrl Trig", "APU 2"): 888,
    ("APU Ctrl Trig", "APU 3"): 1438, ("APU Ctrl Trig", "APU 4"): 908,
    ("APU Stat Trig", "APU 1"): 10, ("APU Stat Trig", "APU 2"): 512,
    ("APU Stat Trig", "APU 3"): 10, ("APU Stat Trig", "APU 4"): 548,
}
DAY2 = {
    ("APS Ctrl Trig", "APS"): 34, ("APS Energy", "APS"): 827, ("APS Stat 60s", "APS"): 827,
    ("APS Stat Trig", "APS"): 73, ("APS Switching Cycles", "APS"): 13,
    ("APU Stat 10s", "APU 1"): 5814, ("APU Stat 10s", "APU 2"): 5814,
    ("APU Stat 10s", "APU 3"): 5867, ("APU Stat 10s", "APU 4"): 5867,
    **{("APU Energy", f"APU {i}"): 827 for i in range(1, 5)},
    ("APU Stat 60s", "APU 1"): 818, ("APU Stat 60s", "APU 2"): 818,
    ("APU Stat 60s", "APU 3"): 827, ("APU Stat 60s", "APU 4"): 827,
    ("APU Ctrl Trig", "APU 1"): 1138, ("APU Ctrl Trig", "APU 2"): 972,
    ("APU Ctrl Trig", "APU 3"): 2134, ("APU Ctrl Trig", "APU 4"): 1374,
    ("APU Stat Trig", "APU 1"): 187, ("APU Stat Trig", "APU 2"): 626,
    ("APU Stat Trig", "APU 3"): 19, ("APU Stat Trig", "APU 4"): 641,
}

SCHEMA_WIDTHS = {  # number of value columns after TimeStamp, including Milliseconds
    "APS Ctrl Trig": 20, "APS Energy": 14, "APS Stat 10s": 1, "APS Stat 60s": 9, "APS Stat Trig": 18,
    "APS Switching Cycles": 12, "APU Ctrl Trig": 15, "APU Stat 10s": 19, "APU Stat 60s": 6,
    "APU Stat Trig": 20, "APU Energy": 24,
}


@pytest.mark.samples
@pytest.mark.parametrize("fixture,expected,total", [("sample_day1", DAY1, 56603), ("sample_day2", DAY2, 38825)])
def test_sample_counts(request, fixture, expected, total):
    p = read_log(request.getfixturevalue(fixture))
    assert p.encoding == "cp1252"
    assert p.has_header
    assert p.data_lines == total
    assert p.read_counts == expected
    assert p.rejected == []
    assert p.bad_values == 0
    # G4: no silently lost rows
    assert p.read_total + len(p.rejected) == p.data_lines


def test_schemas(sample_day1):
    p = read_log(sample_day1)
    assert {k: len(v) for k, v in p.schemas.items()} == SCHEMA_WIDTHS
    assert p.schemas["APS Stat 60s"][0] == "Tamb/°C"  # the ° character decoded correctly from cp1252
    assert ("APS Stat 10s", "APS") not in p.tables  # group with a schema but no data


def test_milliseconds_merged_into_time(sample_day2):
    df = read_log(sample_day2).tables[("APU Stat Trig", "APU 1")]
    assert "Milliseconds/ms" not in df.columns
    hit = df[df["time"] == pd.Timestamp("2026-08-11 13:29:32.389")]
    assert len(hit) == 1
    assert hit["OpState"].iloc[0] == 50
    assert df["time"].dtype == "datetime64[ms]"


def test_values_exact(sample_day1):
    df = read_log(sample_day1).tables[("APU Stat 10s", "APU 1")]
    first = df.iloc[0]
    assert first["VL1N/V"] == 382.1751
    assert first["f/Hz"] == 50.24466


def _write(tmp_path, text, name="APS-000001_20260101_000000.csv", encoding="cp1252"):
    p = tmp_path / name
    p.write_bytes(text.replace("\n", "\r\n").encode(encoding))
    return p


HEADER = "Log Type;System;Time Stamp;Column Header...\n"
SCHEMA = ("APU Stat Trig;APU;TimeStamp;Milliseconds/ms;OpState;Error1;Error2\n"
          "APU Stat 60s;APU;TimeStamp;TInd/°C;Hum/%RH;\n")


def test_rejections_are_counted(tmp_path):
    body = (
        "APU Stat Trig;APU 1;2026-01-01 00:00:00;009;50;0;0\n"          # ok
        "APU Stat Trig;APU 1;2026-01-01 00:00:01;019;50;0\n"            # missing column
        "APU Stat Trig;APU 1;2026-01-01 00:00:02;029;50;0;0;7\n"        # extra column
        "APU Stat Trig;APU 1;2026-13-01 00:00:03;039;50;0;0\n"          # month 13
        "APU Stat Trig;APU 1;2026-01-01 00:00:04;abc;50;0;0\n"          # bad milliseconds
        "APU Stat 60s;APU 1;2026-01-01 00:00:00;38.5;41.0;\n"           # ok, trailing ; at end of line
        "APU Stat 60s;APU 1;2026-01-01 00:01:00;x;41.0\n"               # ok, non-numeric cell
        "Mystery;APS;2026-01-01 00:00:00;1\n"                            # no schema yet
        "\n"                                                             # empty line: skipped
    )
    p = read_log(_write(tmp_path, HEADER + SCHEMA + body))
    assert p.data_lines == 8
    assert p.read_counts == {("APU Stat Trig", "APU 1"): 1, ("APU Stat 60s", "APU 1"): 2}
    reasons = [r.reason for r in p.rejected]
    assert reasons.count(R.NO_SCHEMA) == 1
    assert reasons.count(R.BAD_TIMESTAMP) == 1
    assert reasons.count(R.BAD_MS) == 1
    assert sum(r.startswith(R.FIELD_COUNT) for r in reasons) == 2
    assert p.read_total + len(p.rejected) == p.data_lines
    assert [r.line_no for r in p.rejected] == sorted(r.line_no for r in p.rejected)
    df = p.tables[("APU Stat 60s", "APU 1")]
    assert math.isnan(df["TInd/°C"].iloc[1])
    assert p.bad_values == 1


def test_utf8_file_is_detected(tmp_path):
    body = "APU Stat 60s;APU 1;2026-01-01 00:00:00;38.5;41.0\n"
    p = read_log(_write(tmp_path, HEADER + SCHEMA + body, encoding="utf-8"))
    assert p.encoding == "utf-8"
    assert "TInd/°C" in p.schemas["APU Stat 60s"]
    assert any("utf-8" in w for w in p.warnings)


def test_missing_header_is_warned_not_fatal(tmp_path):
    body = "APU Stat 60s;APU 1;2026-01-01 00:00:00;38.5;41.0\n"
    p = read_log(_write(tmp_path, SCHEMA + body))
    assert not p.has_header
    assert p.read_total == 1
    assert p.warnings
