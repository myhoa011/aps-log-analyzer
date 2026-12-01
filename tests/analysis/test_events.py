"""Event timeline from the Stat Trig logs (SPEC R4)."""

import pandas as pd

from aps_log_analyzer.analysis import events as E
from aps_log_analyzer.analysis.events import events_for_device, events_from_trig

SERIAL = "APS-000346"


def test_fault_sequence_ms_order(loaded_store, book):
    ev = events_for_device(loaded_store, SERIAL, book)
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


def test_long_warning_one_appear_one_clear(loaded_store, book):
    ev = events_for_device(loaded_store, SERIAL, book)
    w14 = ev[(ev["system"] == "APS") & (ev["kind"] == E.WARNING) & (ev["code"] == 14)]
    # every appearance is followed by exactly one clear, not repeated for every record
    actions = w14["action"].tolist()
    assert actions == [E.APPEAR, E.CLEAR] * (len(actions) // 2) + ([E.APPEAR] if len(actions) % 2 else [])
    # warning 48 is active from start to end of both days: a single event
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
