"""Tên file và tên sheet khi xuất."""

import pandas as pd

from aps_log_analyzer.export.naming import range_tag, safe_filename, sheet_title


def test_names():
    assert safe_filename('APS-000346_APU Stat 10s: "APU 1"') == "APS-000346_APU Stat 10s- -APU 1"
    assert sheet_title("a/b" * 20, 2).endswith(" (2)") and len(sheet_title("a/b" * 20, 2)) == 31
    lo, hi = pd.Timestamp("2026-08-11 13:27:32"), pd.Timestamp("2026-08-11 13:31:33")
    assert range_tag(lo, hi) == "20260811-1327_20260811-1331" and range_tag(None, hi) == ""
