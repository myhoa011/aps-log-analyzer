import numpy as np
import pandas as pd
import pytest

from aps_log_analyzer.analysis import events as E
from aps_log_analyzer.analysis.events import events_for_device, events_from_trig
from aps_log_analyzer.analysis.violations import violations
from aps_log_analyzer.data.store import DataStore
from aps_log_analyzer.domain.codes import CodeBook, table_for
from aps_log_analyzer.domain.thresholds import Threshold, load_thresholds

SERIAL = "APS-000346"


@pytest.fixture(scope="module")
def book():
    return CodeBook.load()


@pytest.fixture(scope="module")
def store():
    from pathlib import Path
    s = DataStore()
    root = Path(__file__).resolve().parents[1] / "samples"
    s.load(sorted(root.glob("*.csv")))
    return s


# ---------- bảng mã ----------
def test_codebook_sizes(book):
    assert len(book.tables["aps_error"]) == 51
    assert len(book.tables["apu_error"]) == 102  # sách không có mã 15, 45, 55
    assert len(book.tables["aps_warning"]) == 62  # sách không có mã 16-21
    assert book.describe("apu_error", 78) == "78 – Driver L3"
    assert book.describe("apu_error", 106) == "Mã 106 (chưa có mô tả)"
    assert book.describe("aps_opstate", 20000) == "Mã 20000 (chưa có mô tả)"
    assert book.describe("apu_opstate", 3020) == "3020 – MPPT current limit"


def test_table_for():
    assert table_for("APS", "error") == "aps_error"
    assert table_for("APU 3", "error") == "apu_error"
    assert table_for("APU 1", "opstate") == "apu_opstate"


# ---------- sự kiện ----------
def test_fault_sequence_ms_order(store, book):
    ev = events_for_device(store, SERIAL, book)
    w = ev[(ev["time"] >= "2026-08-11 13:29:32") & (ev["time"] < "2026-08-11 13:29:33")]
    first_ms = w.groupby("system")["time"].min().dt.strftime("%H:%M:%S.%f").str[:12].to_dict()
    assert first_ms == {"APU 1": "13:29:32.389", "APU 2": "13:29:32.389",
                        "APS": "13:29:32.399", "APU 3": "13:29:32.459", "APU 4": "13:29:32.459"}
    apu1 = w[(w["system"] == "APU 1") & (w["kind"] == E.ERROR) & (w["action"] == E.APPEAR)]
    at389 = apu1[apu1["time"] == pd.Timestamp("2026-08-11 13:29:32.389")]["code"].tolist()
    at399 = apu1[apu1["time"] == pd.Timestamp("2026-08-11 13:29:32.399")]["code"].tolist()
    assert at389 == [78, 10, 79, 106, 85, 87]
    assert at399 == [89, 56]
    assert "Mã 106 (chưa có mô tả)" in apu1["text"].tolist()


def test_long_warning_one_appear_one_clear(store, book):
    ev = events_for_device(store, SERIAL, book)
    w14 = ev[(ev["system"] == "APS") & (ev["kind"] == E.WARNING) & (ev["code"] == 14)]
    # mỗi lần xuất hiện có đúng một lần hết sau đó, không lặp ở mỗi bản ghi
    actions = w14["action"].tolist()
    assert actions == [E.APPEAR, E.CLEAR] * (len(actions) // 2) + ([E.APPEAR] if len(actions) % 2 else [])
    # cảnh báo 48 có từ đầu tới cuối 2 ngày: chỉ 1 sự kiện
    assert ev[(ev["system"] == "APS") & (ev["code"] == 48) & (ev["kind"] == E.WARNING)]["action"].tolist() == [E.PRESENT]


def test_events_synthetic(book):
    t = pd.to_datetime(["2026-01-01 00:00:00", "2026-01-01 00:00:01", "2026-01-01 00:00:02",
                        "2026-01-01 00:00:03"]).astype("datetime64[ms]")
    df = pd.DataFrame({"time": t, "OpState": [50, 50, 3020, 3020],
                       "Error1": [0, 78, 78, 0], "Error2": [0, 0, 56, 0]})
    ev = events_from_trig(df, "APU 1", book)
    assert ev[["action", "code"]].values.tolist() == [
        [E.INITIAL, 50], [E.APPEAR, 78], [E.CHANGE, 3020], [E.APPEAR, 56], [E.CLEAR, 78], [E.CLEAR, 56]]
    assert ev.iloc[2]["text"] == "50 – Off → 3020 – MPPT current limit"


# ---------- ngưỡng ----------
def _series(values, step_s=10):
    t = pd.date_range("2026-01-01", periods=len(values), freq=f"{step_s}s").astype("datetime64[ms]")
    return pd.DataFrame({"time": t, "VL1N/V": values})


def test_violations_min_duration():
    df = _series([300, 250, 300, 250, 250, 250, 300, np.nan, 200])
    thr = Threshold("VL1N", "<", 260)
    v = violations(df, thr)
    assert v[["duration_s", "points"]].values.tolist() == [[0, 1], [20, 3], [0, 1]]
    assert v["extreme"].tolist() == [250, 250, 200]
    v10 = violations(df, Threshold("VL1N", "<", 260, min_duration_s=10))
    assert v10["duration_s"].tolist() == [20]


def test_violations_gt_and_missing_column():
    df = _series([1, 5, 6, 1])
    assert violations(df, Threshold("VL1N", ">", 4))["extreme"].tolist() == [6]
    assert violations(df, Threshold("Vdc", ">", 4)).empty
    with pytest.raises(ValueError):
        Threshold("VL1N", ">=", 4)


def test_default_thresholds():
    ths = load_thresholds()
    assert {(t.parameter, t.op, t.value) for t in ths} == {("VL1N", "<", 260), ("VL2N", "<", 260), ("VL3N", "<", 260)}
