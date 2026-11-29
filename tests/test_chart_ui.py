"""Test trang Biểu đồ và hộp thoại ngưỡng (Qt offscreen)."""

import os
import time

import pandas as pd
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aps_log_analyzer.domain import thresholds as T  # noqa: E402
from aps_log_analyzer.ui.main_window import CHART, EVENTS, MainWindow  # noqa: E402

SAMPLES = os.path.join(os.path.dirname(__file__), "..", "samples")


@pytest.fixture(scope="module")
def win():
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.resize(1400, 900)
    w.show()
    w.load_page.set_folder(SAMPLES)
    w.load_page.btn_load.click()
    t0 = time.perf_counter()
    while w.result is None and time.perf_counter() - t0 < 60:
        app.processEvents()
        time.sleep(0.01)
    w.go(CHART)
    app.processEvents()
    return w


def test_defaults(win):
    cp = win.chart_page
    assert win.data_pages_visible()
    assert cp.log_type.currentText() == "APU Stat 10s"
    assert cp.selected_params() == ["VL1N", "Vdc"]
    assert cp.selected_systems() == ["APU 1", "APU 2", "APU 3", "APU 4"]
    assert len(cp._plots) == 2
    assert [c[0] for c in cp._curves[0]] == ["APU 1", "APU 2", "APU 3", "APU 4"]


def test_one_panel_per_parameter_and_max(win):
    cp = win.chart_page
    cp.select_params(["VL1N", "VL2N", "VL3N"])
    assert len(cp._plots) == 3
    for i in range(cp.param_list.count()):  # bật thêm cho tới quá giới hạn
        cp.param_list.item(i).setCheckState(Qt.Checked)
    assert len(cp.selected_columns()) == 6
    assert "tối đa" in cp.param_hint.text()
    cp.select_params(["VL1N", "Vdc"])


def test_system_toggle_keeps_colors(win):
    cp = win.chart_page
    cp.system_chips["APU 2"].setChecked(False)
    assert [c[0] for c in cp._curves[0]] == ["APU 1", "APU 3", "APU 4"]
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
    assert x1 - x0 < 400  # đang xem quanh thời điểm sự cố, không phải cả 2 ngày
    ev.search.setText("")
    cp.time.reset()
    win.go(EVENTS)
    win.go(CHART)


def test_skip_night(win):
    cp = win.chart_page
    cp.skip_night.setChecked(True)
    x = cp._curves[0][0][1]
    x = x[~pd.isna(x)]
    assert x.max() - x.min() <= 2 * cp.window.span  # 2 ngày × 12 giờ ban ngày, không còn ban đêm
    cp.skip_night.setChecked(False)


def test_trig_log_drawn_as_steps(win):
    cp = win.chart_page
    cp.log_type.setCurrentText("APU Stat Trig")
    cp.select_params(["OpState"])
    x = cp._curves[0][0][1]
    assert (pd.Series(x).diff() == 0).any()  # bậc thang: các cặp x trùng nhau
    cp.log_type.setCurrentText("APU Stat 10s")
    cp.select_params(["VL1N", "Vdc"])


def test_day_compare(win):
    cp = win.chart_page
    cp.mode_day.setChecked(True)
    assert len(cp.selected_systems()) == 1
    assert cp.day_base.currentText() == "11/08/2026"
    labels = [c[0] for c in cp._curves[0]]
    assert labels == ["11/08 (gốc)", "10/08"]
    hidden = [cp.day_refs.item(i).isHidden() for i in range(cp.day_refs.count())]
    assert hidden == [False, True]  # ngày gốc không có trong 'So với ngày'
    assert cp._curves[0][0][1].max() <= 24
    cp.mode_time.setChecked(True)
    for b in cp.system_chips.values():
        b.setChecked(True)


def test_threshold_lines_and_violations(win, tmp_path, monkeypatch):
    cp = win.chart_page
    cp.thresholds = [T.Threshold("VL1N", "<", 370, 0, "APU Stat 10s", "test")]
    cp.redraw()
    items = cp._plots[0].items
    scatters = [i for i in items if hasattr(i, "opts") and i.opts.get("symbol") == "o"]
    assert scatters, "phải có điểm vượt ngưỡng (VL1N có lúc dưới 370 V)"
    cp.reload_thresholds()


def test_save_thresholds_roundtrip(tmp_path, monkeypatch):
    (tmp_path / "thresholds.json").write_text('{"_note": "giữ lại", "thresholds": []}', encoding="utf-8")
    monkeypatch.setattr("aps_log_analyzer.config.config_dir", lambda: tmp_path)
    items = [T.Threshold("Riso12", "<", 50, 60, "APS Stat 60s", "Người dùng")]
    T.save_thresholds(items)
    assert T.load_thresholds() == items
    assert "giữ lại" in (tmp_path / "thresholds.json").read_text(encoding="utf-8")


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
    from aps_log_analyzer.export.tables import export_table
    from aps_log_analyzer.ui.common.export_dialogs import run_busy
    dp = win.data_page
    job = dp.export_payload()
    assert job["sheet"] == "APU Stat 10s - APU 1" and job["name"].startswith("APS-000346_APU Stat 10s_APU 1_")
    out = run_busy(win, "test", export_table, job["df"], tmp_path / "d.xlsx", job["headers"], job["sheet"], job["info"])
    ws = load_workbook(out, read_only=True)[job["sheet"]]
    assert sum(1 for _ in ws.iter_rows()) - 1 == dp.model.rowCount()  # số dòng khớp với bảng (tiêu chí R8)
    assert next(ws.iter_rows(max_row=1, values_only=True))[:2] == ("Thời điểm", "VL1N (V)")
    ep = win.events_page
    ep.search.setText("Driver L3")
    job = ep.export_payload()
    path = run_busy(win, "test", export_table, job["df"], tmp_path / "e.csv", job["headers"])
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0] == "Thời điểm;System;Loại;Diễn biến;Mã;Mô tả" and len(lines) - 1 == ep.model.rowCount()
    ep.search.setText("")
