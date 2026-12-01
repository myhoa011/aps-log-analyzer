"""Events view model: filtering, chip counts, export. No Qt needed."""

import pandas as pd

from aps_log_analyzer.analysis import events as E
from aps_log_analyzer.viewmodels import events as vm
from aps_log_analyzer.viewmodels.events import EventFilter

SERIAL = "APS-000346"


def test_no_filter_shows_everything_and_counts(loaded_events):
    ev = loaded_events[SERIAL]
    flt = EventFilter()
    assert len(flt.apply(ev)) == len(ev) == 2963
    by_kind, by_sys = flt.counts(ev)
    assert by_kind == {E.ERROR: 492, E.WARNING: 139, E.STATE: 2332}
    assert by_sys == {"APS": 146, "APU 1": 280, "APU 2": 1319, "APU 3": 29, "APU 4": 1189}
    assert vm.systems_of(ev) == ["APS", "APU 1", "APU 2", "APU 3", "APU 4"]  # APS first


def test_search_by_text_or_exact_code(loaded_events):
    ev = loaded_events[SERIAL]
    assert set(EventFilter(search="Driver L3").apply(ev)["code"]) == {78}
    assert set(EventFilter(search="78").apply(ev)["code"]) == {78}  # codes match exactly, 178 is not included


def test_counts_follow_other_filters(loaded_events):
    """Kind chip counts follow the enabled Systems, and vice versa."""
    ev = loaded_events[SERIAL]
    flt = EventFilter(kinds=[E.WARNING], systems=["APS"])
    shown = flt.apply(ev)
    assert set(shown["kind"]) == {E.WARNING} and set(shown["system"]) == {"APS"}
    by_kind, by_sys = flt.counts(ev)
    assert by_kind[E.WARNING] == len(shown)
    warnings_per_system = ev[ev["kind"] == E.WARNING]["system"].value_counts().to_dict()
    assert by_sys == warnings_per_system and by_sys["APS"] == len(shown)


def test_time_range_and_hide_initial(loaded_events):
    ev = loaded_events[SERIAL]
    day11 = EventFilter(lo=pd.Timestamp("2026-08-11"), hi=pd.Timestamp("2026-08-11 23:59:59.999"))
    assert set(day11.apply(ev)["time"].dt.day) == {11}
    hidden = EventFilter(hide_initial=True).apply(ev)
    assert not hidden["action"].isin([E.PRESENT, E.INITIAL]).any() and len(hidden) < len(ev)


def test_empty_results_and_texts(loaded_events):
    ev = loaded_events[SERIAL]
    assert EventFilter(kinds=[]).apply(ev).empty
    assert EventFilter().apply(None).columns.tolist() == list(vm.HEADERS)
    assert vm.count_text(0, 0) == "Không có sự kiện"
    assert vm.count_text(5, 2963) == "Hiện 5 / 2,963 sự kiện"
    assert vm.extent(None) == (None, None)


def test_export_job(loaded_events):
    ev = loaded_events[SERIAL]
    flt = EventFilter(search="Driver L3", kinds=[E.ERROR])
    job = vm.export_job(flt.apply(ev), SERIAL, flt)
    assert job.sheet == "Sự kiện" and job.noun == "sự kiện" and job.name.startswith("APS-000346_SuKien_20260811-1329")
    assert job.info["Tìm"] == "Driver L3" and job.info["Loại"] == E.ERROR and job.info["System"] == "Tất cả"
    assert job.rows == len(flt.apply(ev))
