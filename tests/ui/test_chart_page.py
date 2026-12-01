"""Chart page: widgets wired to the view model, drawing, hover, jump from events, PNG, background export."""

import pandas as pd
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QApplication

from aps_log_analyzer.domain import thresholds as T
from aps_log_analyzer.ui.main_window import CHART, EVENTS


def test_defaults(win):
    cp = win.chart_page
    assert win.data_pages_visible()
    assert cp.log_type.currentText() == "APU Stat 10s"
    assert cp.selected_params() == ["VL1N", "VL2N", "VL3N", "Vdc"]
    assert cp.selected_systems() == ["APU 1", "APU 2", "APU 3", "APU 4"]
    assert len(cp._plots) == 2  # the 3 phase voltages share one panel, Vdc has its own
    assert cp.panels[0].title == "Điện áp pha" and cp.panels[0].params == ["VL1N", "VL2N", "VL3N"]
    assert [c.label for c in cp.panels[1].curves] == ["APU 1", "APU 2", "APU 3", "APU 4"]


def test_same_quantity_shares_one_panel_and_max(win):
    cp = win.chart_page
    cp.select_params(["VL1N", "VL2N", "VL3N", "VL12", "VL23", "VL31"])
    assert [p.title for p in cp.panels] == ["Điện áp pha", "Điện áp dây"] and len(cp._plots) == 2
    assert cp._plots[0].layout.rowMaximumHeight(0) > 30  # 2-line title: line styles + the APUs
    for i in range(cp.param_list.count()):  # check more until past the panel limit
        cp.param_list.item(i).setCheckState(Qt.Checked)
    assert len(cp._plots) == 6 and "tối đa 6 khung" in cp.param_hint.text()
    cp.select_params(["VL1N", "Vdc"])


def test_system_toggle_keeps_colors(win):
    cp = win.chart_page
    cp.system_chips["APU 2"].setChecked(False)
    assert [c.label for c in cp.panels[-1].curves] == ["APU 1", "APU 3", "APU 4"]
    cp.system_chips["APU 2"].setChecked(True)


def test_hover_reads_values(win):
    cp = win.chart_page
    p = cp._plots[0]
    c = p.sceneBoundingRect().center()
    cp._mouse_moved(QPointF(c.x(), c.y()))
    assert cp._vlines[0].isVisible()
    assert "APU 1 <b>" in p.titleLabel.text


def test_jump_from_event(win):
    ev = win.events_page
    ev.search.setText("Driver L3")
    win.events_page._activated(ev.model.index(0, 0))
    cp = win.chart_page
    assert win.current_page == CHART
    assert cp.focus_time == pd.Timestamp("2026-08-11 13:29:32.389")
    lo, hi = cp.time.bounds()
    assert lo <= cp.focus_time <= hi and (hi - lo) < pd.Timedelta(minutes=5)
    x0, x1 = cp._plots[0].vb.viewRange()[0]
    assert x1 - x0 < 400  # viewing around the fault, not both days
    ev.search.setText("")
    cp.time.reset()
    win.go(EVENTS)
    win.go(CHART)


def test_skip_night(win):
    cp = win.chart_page
    cp.skip_night.setChecked(True)
    x = cp.panels[0].curves[0].x
    x = x[~pd.isna(x)]
    assert x.max() - x.min() <= 2 * cp.window.span  # 2 days × 12 daytime hours, no night
    cp.skip_night.setChecked(False)


def test_trig_log_drawn_as_steps(win):
    cp = win.chart_page
    cp.log_type.setCurrentText("APU Stat Trig")
    cp.select_params(["OpState"])
    x = cp.panels[0].curves[0].x
    assert (pd.Series(x).diff() == 0).any()  # steps: pairs of equal x values
    cp.log_type.setCurrentText("APU Stat 10s")
    cp.select_params(["VL1N", "Vdc"])


def test_day_compare(win):
    cp = win.chart_page
    cp.mode_day.setChecked(True)
    assert len(cp.selected_systems()) == 1
    assert cp.day_base.currentText() == "11/08/2026"
    labels = [c.label for c in cp.panels[0].curves]
    assert labels == ["11/08 (gốc)", "10/08"]
    hidden = [cp.day_refs.item(i).isHidden() for i in range(cp.day_refs.count())]
    assert hidden == [False, True]  # the base day is not offered as a comparison day
    assert cp.panels[0].curves[0].x.max() <= 24
    cp.mode_time.setChecked(True)
    for b in cp.system_chips.values():
        b.setChecked(True)


def test_threshold_lines_and_violations(win, tmp_path, monkeypatch):
    cp = win.chart_page
    cp.thresholds = [T.Threshold("VL1N", "<", 370, 0, "APU Stat 10s", "test")]
    cp.redraw()
    items = cp._plots[0].items
    scatters = [i for i in items if hasattr(i, "opts") and i.opts.get("symbol") == "o"]
    assert scatters, "expected violation markers (VL1N drops below 370 V)"
    cp.reload_thresholds()


def test_threshold_dialog_reads_rows():
    from aps_log_analyzer.ui.pages.threshold_dialog import ThresholdDialog
    QApplication.instance() or QApplication([])
    d = ThresholdDialog({"APU Stat 10s": ["VL1N", "Vdc"]})
    n = d.table.rowCount()
    d._add_row(T.Threshold("Vdc", ">", 1300, 5, "APU Stat 10s", "thử"))
    got = d.thresholds()
    assert len(got) == n + 1
    assert got[-1] == T.Threshold("Vdc", ">", 1300, 5, "APU Stat 10s", "thử")


def test_png_has_title_and_chart(win, tmp_path):
    cp = win.chart_page
    cp.time.reset()
    img = cp.chart_image()
    assert "APS-000346" in cp.chart_title() and "APU Stat 10s" in cp.chart_title()
    shot = cp.canvas.grab().toImage()
    assert img.width() == shot.width() and img.height() > shot.height()
    assert img.save(str(tmp_path / "c.png"), "PNG")
    assert (tmp_path / "c.png").stat().st_size > 10_000


def test_export_data_and_events_in_background(win, tmp_path):
    from openpyxl import load_workbook
    from aps_log_analyzer.ui.common.workers import run_busy
    dp = win.data_page
    job = dp.export_job()
    assert job.sheet == "APU Stat 10s - APU 1" and job.name.startswith("APS-000346_APU Stat 10s_APU 1_")
    out = run_busy(win, "test", job.write, tmp_path / "d.xlsx")
    ws = load_workbook(out, read_only=True)[job.sheet]
    assert sum(1 for _ in ws.iter_rows()) - 1 == dp.model.rowCount()  # row count matches the table (criterion R8)
    assert next(ws.iter_rows(max_row=1, values_only=True))[:2] == ("Thời điểm", "VL1N (V)")
    ep = win.events_page
    ep.search.setText("Driver L3")
    job = ep.export_job()
    path = run_busy(win, "test", job.write, tmp_path / "e.csv")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0] == "Thời điểm;System;Loại;Diễn biến;Mã;Mô tả" and len(lines) - 1 == ep.model.rowCount()
    ep.search.setText("")
