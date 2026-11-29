"""View model trang Biểu đồ: dữ liệu từng khung, trục, rê chuột, tiêu đề ảnh. Không cần Qt."""

import numpy as np
import pandas as pd
import pytest

from aps_log_analyzer.domain.thresholds import Threshold
from aps_log_analyzer.viewmodels import chart as vm
from aps_log_analyzer.viewmodels.chart import DAY_MODE, ChartRequest
from aps_log_analyzer.viewmodels.palette import SYSTEM_COLOR

SERIAL = "APS-000346"
APUS = ["APU 1", "APU 2", "APU 3", "APU 4"]


@pytest.fixture
def build(loaded_store, loaded_events, params):
    def run(req, thresholds=()):
        return vm.build_panels(loaded_store, loaded_events, list(thresholds), params, req)
    return run


def req(**kw):
    base = dict(serial=SERIAL, log_type="APU Stat 10s", columns=["VL1N/V", "Vdc/V"], systems=APUS)
    base.update(kw)
    return ChartRequest(**base)


def test_one_panel_per_parameter_with_fixed_system_colours(build):
    panels = build(req())
    assert [p.title for p in panels] == ["VL1N", "Vdc"] and panels[0].unit == "V"
    assert [c.label for c in panels[0].curves] == APUS
    assert [c.color for c in panels[0].curves] == [SYSTEM_COLOR[s] for s in APUS]
    assert len(panels[0].event_xs) > 0  # vạch lỗi bật mặc định
    assert build(req(systems=[])) == [] and build(req(columns=[])) == []


def test_colours_follow_system_not_position(build):
    curves = build(req(systems=["APU 3"]))[0].curves
    assert curves[0].color == SYSTEM_COLOR["APU 3"]


def test_trig_log_is_drawn_as_steps(build):
    x = build(req(log_type="APU Stat Trig", columns=["OpState"]))[0].curves[0].x
    assert (np.diff(x) == 0).any()  # bậc thang: các cặp x trùng nhau


def test_skip_night_compresses_axis(build):
    p = build(req(skip_night=True))[0]
    x = p.curves[0].x
    x = x[~np.isnan(x)]
    assert x.max() - x.min() <= 2 * vm.DAY_WINDOW.span  # 2 ngày × 12 giờ, không còn ban đêm
    assert len(p.separators) == 1  # một vạch ngăn giữa 10/08 và 11/08


def test_day_compare(build, loaded_store):
    days = vm.days_of(loaded_store, SERIAL, "APU Stat 10s")
    assert [f"{d:%d/%m}" for d in days] == ["10/08", "11/08"]
    base = days[-1]
    p = build(req(mode=DAY_MODE, systems=["APU 1"], base_day=base, ref_days=vm.default_ref_days(days, base)))[0]
    assert [c.label for c in p.curves] == ["11/08 (gốc)", "10/08"]
    assert p.curves[0].width > p.curves[1].width and p.curves[0].x.max() <= 24
    assert p.x_range == (0.0, 24.0) and len(p.event_xs) == 0


def test_thresholds_and_violations(build):
    thr = [Threshold("VL1N", "<", 370, 0, "APU Stat 10s", "test")]
    p = build(req(), thr)[0]
    assert p.threshold_lines == [(370, "Ngưỡng < 370")]
    assert p.markers and all(len(x) == len(y) > 0 for x, y in p.markers)
    assert build(req(show_thresholds=False), thr)[0].markers == []
    other = [Threshold("VL1N", "<", 370, 0, "APU Stat 60s", "")]  # ngưỡng của Log Type khác: không áp dụng
    assert build(req(), other)[0].threshold_lines == []


def test_focus_hover_and_labels(build):
    ts = pd.Timestamp("2026-08-11 13:29:32.389")
    r = req(focus_time=ts, show_events=False)
    p = build(r)[0]
    assert p.focus_x == vm.view_x(ts, r) and len(p.event_xs) == 0
    values = dict((c.label, v) for c, v in vm.hover_values(p, p.focus_x))
    assert set(values) == set(APUS) and all(v is None or 300 < v < 450 for v in values.values())
    assert vm.x_label(p.focus_x, r.mode, False) == "11/08/2026 13:29:32"
    assert vm.x_label(13.5, DAY_MODE, False) == "13:30"
    lo, hi = vm.focus_window(ts)
    assert (lo, hi) == (pd.Timestamp("2026-08-11 13:27:32"), pd.Timestamp("2026-08-11 13:31:33"))
    assert vm.is_daytime(ts) and not vm.is_daytime(pd.Timestamp("2026-08-11 19:00"))


def test_title_and_file_name():
    r = req()
    x0, x1 = vm.to_x(pd.Timestamp("2026-08-11 13:00")), vm.to_x(pd.Timestamp("2026-08-11 14:00"))
    assert vm.chart_title(r, x0, x1) == ("APS-000346  ·  APU Stat 10s  ·  11/08/2026 13:00:00 → 11/08/2026 14:00:00")
    d = req(mode=DAY_MODE, systems=["APU 1"])
    assert vm.chart_title(d, 0, 24, "11/08/2026", ["10/08/2026"]).endswith("APU 1  ·  Ngày 11/08/2026 so với 10/08/2026")
    assert vm.png_name(r) == "APS-000346_APU Stat 10s_VL1N_Vdc"


def test_plottable_columns_skip_error_codes(loaded_store):
    cols = vm.plottable_columns(loaded_store, SERIAL, "APU Stat Trig")
    assert "OpState" in cols and not any(c.startswith(("Error", "Warning")) for c in cols)
    assert "APU Stat 10s" in vm.plottable_log_types(loaded_store, SERIAL)
