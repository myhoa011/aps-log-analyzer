"""Màn hình Biểu đồ (SPEC R5, R6, R7).

Bên trái: chế độ, Log Type, System, thông số, tùy chọn. Bên phải: các khung biểu đồ xếp chồng,
dùng chung trục thời gian, mỗi thông số một khung (không dùng 2 trục y trên một khung).

Hai chế độ:
- Theo thời gian: trục x là thời gian thật (hoặc chỉ ban ngày khi bật 'Bỏ 18:00–06:00').
- So sánh ngày: một System, các ngày chồng lên nhau theo giờ trong ngày (0–24 h).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from aps_log_analyzer.analysis import series as C
from aps_log_analyzer.analysis import events as E
from aps_log_analyzer.analysis.day_window import DayWindow
from aps_log_analyzer.analysis.violations import violations
from aps_log_analyzer.config import param_name
from aps_log_analyzer.data.reader import TIME_COL
from aps_log_analyzer.data.store import DataStore
from aps_log_analyzer.domain.params import ParamBook
from aps_log_analyzer.domain.thresholds import Threshold, find_column, load_thresholds
from aps_log_analyzer.ui.export_ui import ask_save_path, show_saved
from aps_log_analyzer.ui.style import BORDER, MUTED, NAVY, TEXT
from aps_log_analyzer.ui.time_filter import TimeRangeFilter

# Bảng màu phân loại đã kiểm tra mù màu (skill dataviz). Màu đi theo System, không theo thứ tự hiển thị.
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SYS_COLS = 3  # số nút System trên một hàng
SYSTEM_COLOR = {"APU 1": SERIES[0], "APU 2": SERIES[1], "APU 3": SERIES[2], "APU 4": SERIES[3],
                "APU 5": SERIES[4], "APU 6": SERIES[5], "APS": SERIES[6]}
THRESHOLD_COLOR = "#B42318"  # màu trạng thái 'nghiêm trọng', không trùng màu dòng dữ liệu
EVENT_COLOR = "#B42318"
FOCUS_COLOR = NAVY
MAX_PANELS = 6
DEFAULT_PARAMS = ["VL1N", "Vdc"]
TIME_MODE, DAY_MODE = 0, 1

# Tắt khử răng cưa: với vài chục nghìn điểm, bật lên làm mỗi lần phóng to mất ~1,5 s thay vì ~0,1 s (SPEC R5)
pg.setConfigOptions(antialias=False, background="w", foreground=MUTED)


def system_color(system: str, i: int = 0) -> str:
    return SYSTEM_COLOR.get(system, SERIES[i % len(SERIES)])


def _label(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("filterLabel")
    return lb


def _chip(text: str, checkable: bool = True) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName("chip")
    b.setCheckable(checkable)
    b.setCursor(Qt.PointingHandCursor)
    return b


# ---------------------------------------------------------------- trục x
class DayAxis(pg.AxisItem):
    """Trục cho chế độ 'bỏ ban đêm': giá trị là giây trên trục nén, nhãn là giờ thật."""

    def __init__(self, window: DayWindow, **kw):
        super().__init__("bottom", **kw)
        self.window = window

    def tickValues(self, minVal, maxVal, size):
        span = maxVal - minVal
        if span <= 0:
            return []
        steps = [60, 300, 600, 1800, 3600, 7200, 10800, 21600]
        target = span / max(size / 110.0, 1)
        step = next((s for s in steps if s >= target), steps[-1])
        start = np.ceil(minVal / step) * step
        ticks = list(np.arange(start, maxVal, step))
        return [(step, ticks)]

    def tickStrings(self, values, scale, spacing):
        out = []
        for v in values:
            t = C.from_seconds(self.window.to_real(v))
            out.append(t.strftime("%d/%m %H:%M") if (t.hour == int(self.window.start_h) and t.minute == 0)
                       else t.strftime("%H:%M"))
        return out


class TimeAxis(pg.DateAxisItem):
    """Trục thời gian thật, nhãn kiểu Việt Nam (11/08, 13:29), không dùng tên thứ tiếng Anh."""

    def __init__(self, **kw):
        super().__init__("bottom", utcOffset=0, **kw)

    def tickStrings(self, values, scale, spacing):
        out = []
        for v in values:
            t = C.from_seconds(v)
            if spacing >= 86400 or (t.hour == 0 and t.minute == 0 and t.second == 0):
                out.append(t.strftime("%d/%m"))
            elif spacing >= 60:
                out.append(t.strftime("%H:%M"))
            else:
                out.append(t.strftime("%H:%M:%S"))
        return out


class HourAxis(pg.AxisItem):
    """Trục 0–24 h cho chế độ so sánh ngày."""

    def tickStrings(self, values, scale, spacing):
        return [f"{int(v) % 24:02d}:{int(round((v % 1) * 60)) % 60:02d}" for v in values]


class ChartPage(QWidget):
    open_thresholds = Signal()

    def __init__(self, params: ParamBook, parent=None):
        super().__init__(parent)
        self.params = params
        self.store: DataStore | None = None
        self.events: dict[str, pd.DataFrame] = {}
        self.serial = ""
        self.thresholds: list[Threshold] = load_thresholds()
        self.system_chips: dict[str, QPushButton] = {}
        self.window = DayWindow(6, 18)
        self.focus_time: pd.Timestamp | None = None
        self._curves: list[list[tuple[str, np.ndarray, np.ndarray]]] = []  # theo khung: (tên, x, y)
        self._plots: list[pg.PlotItem] = []
        self._vlines: list[pg.InfiniteLine] = []
        self._titles: list[str] = []
        self._units: list[str] = []
        self._busy = False

        # ---------- bảng điều khiển bên trái ----------
        self.mode_time = _chip("Theo thời gian")
        self.mode_day = _chip("So sánh ngày")
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.mode_group.addButton(self.mode_time, TIME_MODE)
        self.mode_group.addButton(self.mode_day, DAY_MODE)
        self.mode_time.setChecked(True)
        self.mode_group.idToggled.connect(self._mode_changed)

        self.log_type = QComboBox()
        self.log_type.currentTextChanged.connect(self._log_type_changed)
        self.sys_box = QGridLayout()  # 3 nút một hàng, đủ chỗ cho APU 1…6 trong khung hẹp
        self.sys_box.setSpacing(6)
        for c in range(SYS_COLS):
            self.sys_box.setColumnStretch(c, 1)
        self.sys_group = QButtonGroup(self)  # chỉ dùng ở chế độ so sánh ngày (chọn 1)
        self.sys_group.setExclusive(False)

        self.param_search = QLineEdit(placeholderText="Tìm thông số")
        self.param_search.setClearButtonEnabled(True)
        self.param_search.textChanged.connect(self._filter_params)
        self.param_list = QListWidget()
        self.param_list.setObjectName("paramList")
        self.param_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.param_list.setTextElideMode(Qt.ElideRight)
        self.param_list.itemChanged.connect(self._param_toggled)
        self.param_hint = QLabel("")
        self.param_hint.setObjectName("muted")

        self.day_base = QComboBox()
        self.day_base.currentIndexChanged.connect(self._base_day_changed)
        self.day_refs = QListWidget()
        self.day_refs.setMaximumHeight(120)
        self.day_refs.itemChanged.connect(self.redraw)

        self.skip_night = QCheckBox("Bỏ 18:00 – 06:00")
        self.skip_night.setToolTip("Ẩn khoảng ban đêm trên biểu đồ; các đoạn ban ngày nằm liền nhau.\n"
                                   "Dữ liệu vẫn còn trong bảng và file xuất.")
        self.show_events = QCheckBox("Vạch lỗi")
        self.show_events.setToolTip("Vạch dọc tại thời điểm xuất hiện lỗi của các System đang chọn")
        self.show_thresholds = QCheckBox("Đường ngưỡng")
        self.show_events.setChecked(True)
        self.show_thresholds.setChecked(True)
        for cb in (self.skip_night, self.show_events, self.show_thresholds):
            cb.toggled.connect(self.redraw)
        self.btn_thresholds = QPushButton("Cài ngưỡng")
        self.btn_thresholds.clicked.connect(self.open_thresholds.emit)

        side = QFrame()
        side.setObjectName("panel")
        side.setFixedWidth(270)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(16, 14, 16, 14)
        sl.setSpacing(8)
        modes = QHBoxLayout()
        modes.addWidget(self.mode_time)
        modes.addWidget(self.mode_day)
        modes.addStretch()
        sl.addLayout(modes)
        sl.addSpacing(4)
        sl.addWidget(_label("Log Type"))
        sl.addWidget(self.log_type)
        sl.addWidget(_label("System"))
        sys_wrap = QWidget()
        sys_wrap.setLayout(self.sys_box)
        self.sys_box.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(sys_wrap)
        self.day_widgets = QWidget()
        dl = QVBoxLayout(self.day_widgets)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(6)
        dl.addWidget(_label("Ngày gốc"))
        dl.addWidget(self.day_base)
        dl.addWidget(_label("So với ngày"))
        dl.addWidget(self.day_refs)
        self.day_widgets.setVisible(False)
        sl.addWidget(self.day_widgets)
        sl.addWidget(_label(f"Thông số (tối đa {MAX_PANELS})"))
        sl.addWidget(self.param_search)
        sl.addWidget(self.param_list, 1)
        sl.addWidget(self.param_hint)
        opts = QHBoxLayout()
        opts.addWidget(self.show_events)
        opts.addWidget(self.show_thresholds)
        opts.addStretch()
        sl.addWidget(self.skip_night)
        sl.addLayout(opts)
        sl.addWidget(self.btn_thresholds)

        # ---------- vùng biểu đồ ----------
        self.time = TimeRangeFilter()
        self.time.changed.connect(self._time_changed)
        self.time_bar = QFrame()
        self.time_bar.setObjectName("panel")
        tb = QHBoxLayout(self.time_bar)
        tb.setContentsMargins(16, 10, 16, 10)
        tb.addWidget(self.time)
        tb.addStretch()

        self.canvas = pg.GraphicsLayoutWidget()
        self.canvas.setBackground("w")
        self.canvas.ci.setSpacing(4)
        self.canvas.scene().sigMouseMoved.connect(self._mouse_moved)
        self.empty_note = QLabel("Chọn ít nhất một thông số ở cột bên trái")
        self.empty_note.setAlignment(Qt.AlignCenter)
        self.empty_note.setObjectName("muted")
        canvas_frame = QFrame()
        canvas_frame.setObjectName("panel")
        cf = QVBoxLayout(canvas_frame)
        cf.setContentsMargins(8, 8, 8, 8)
        cf.addWidget(self.empty_note)
        cf.addWidget(self.canvas, 1)
        self.hint = QLabel("Kéo để dời, lăn chuột để phóng to / thu nhỏ, rê chuột để đọc giá trị")
        self.hint.setObjectName("muted")

        right = QVBoxLayout()
        right.setSpacing(8)
        right.addWidget(self.time_bar)
        right.addWidget(canvas_frame, 1)
        self.btn_png = QPushButton("Lưu ảnh PNG")
        self.btn_png.setToolTip("Lưu các khung biểu đồ đang hiện thành ảnh, có dòng tiêu đề ghi thiết bị và thời gian")
        self.btn_png.clicked.connect(self.save_png)
        foot = QHBoxLayout()
        foot.addWidget(self.hint)
        foot.addStretch()
        foot.addWidget(self.btn_png)
        right.addLayout(foot)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        lay.addWidget(side)
        lay.addLayout(right, 1)

    # ================================================================ dữ liệu vào
    def set_data(self, store: DataStore, events: dict[str, pd.DataFrame]) -> None:
        self.store, self.events = store, events
        self.serial = store.serials()[0] if store.serials() else ""
        self._busy = True
        self.log_type.clear()
        types = [lt for lt in store.log_types(self.serial) if self._numeric_columns(lt)]
        self.log_type.addItems(types)
        if "APU Stat 10s" in types:
            self.log_type.setCurrentText("APU Stat 10s")
        self._busy = False
        self._log_type_changed(self.log_type.currentText())

    def reload_thresholds(self) -> None:
        self.thresholds = load_thresholds()
        self.redraw()

    def _numeric_columns(self, log_type: str) -> list[str]:
        if not self.store:
            return []
        systems = self.store.systems(self.serial, log_type)
        if not systems:
            return []
        df = self.store.table(self.serial, log_type, systems[0])
        skip = ("Error", "Err", "Warning")
        return [c for c in df.columns if c != TIME_COL and not param_name(c).startswith(skip)]

    def _log_type_changed(self, log_type: str) -> None:
        if self._busy or not self.store:
            return
        self._busy = True
        prev_systems = {s for s, b in self.system_chips.items() if b.isChecked()}
        for b in self.system_chips.values():
            self.sys_group.removeButton(b)
        while self.sys_box.count():
            w = self.sys_box.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self.system_chips = {}
        systems = self.store.systems(self.serial, log_type)
        for i, s in enumerate(systems):
            b = _chip(s)
            b.setChecked(not prev_systems or s in prev_systems)
            b.setStyleSheet(f"QPushButton#chip:checked {{ border-color: {system_color(s, i)}; "
                            f"border-width: 2px; color: {TEXT}; }}")
            b.toggled.connect(self.redraw)
            self.sys_group.addButton(b)
            self.sys_box.addWidget(b, i // SYS_COLS, i % SYS_COLS)
            self.system_chips[s] = b
        if not any(b.isChecked() for b in self.system_chips.values()) and systems:
            self.system_chips[systems[0]].setChecked(True)

        prev_params = set(self.selected_params()) or set(DEFAULT_PARAMS)
        self.param_list.clear()
        for col in self._numeric_columns(log_type):
            it = QListWidgetItem(f"{self.params.title(col)}   {self.params.info(col).get('label', '')}")
            it.setData(Qt.UserRole, col)
            it.setToolTip(self.params.tooltip(col))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if param_name(col) in prev_params else Qt.Unchecked)
            self.param_list.addItem(it)
        if not self.selected_params() and self.param_list.count():
            self.param_list.item(0).setCheckState(Qt.Checked)
        self._filter_params(self.param_search.text())
        self._fill_days()
        self._apply_mode_rules()
        self._busy = False
        self._set_extent()
        self.redraw()

    def _fill_days(self) -> None:
        days = sorted({d for s in self.store.systems(self.serial, self.log_type.currentText())
                       for d in self.store.table(self.serial, self.log_type.currentText(), s)[TIME_COL]
                       .dt.normalize().unique()})
        prev_base = self.day_base.currentData()
        self.day_base.blockSignals(True)
        self.day_refs.blockSignals(True)
        self.day_base.clear()
        self.day_refs.clear()
        for d in days:
            d = pd.Timestamp(d)
            self.day_base.addItem(f"{d:%d/%m/%Y}", d)
            it = QListWidgetItem(f"{d:%d/%m/%Y}")
            it.setData(Qt.UserRole, d)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked)
            self.day_refs.addItem(it)
        if days:
            idx = self.day_base.findData(prev_base) if prev_base is not None else -1
            self.day_base.setCurrentIndex(idx if idx >= 0 else len(days) - 1)
            for i in range(self.day_refs.count()):  # mặc định so với các ngày còn lại
                if i != self.day_base.currentIndex():
                    self.day_refs.item(i).setCheckState(Qt.Checked)
        self.day_base.blockSignals(False)
        self.day_refs.blockSignals(False)
        self._hide_base_in_refs()

    def _hide_base_in_refs(self) -> None:
        """Ngày gốc không nằm trong danh sách 'So với ngày'."""
        base = self.day_base.currentData()
        self.day_refs.blockSignals(True)
        for i in range(self.day_refs.count()):
            it = self.day_refs.item(i)
            is_base = it.data(Qt.UserRole) == base
            it.setHidden(is_base)
            if is_base:
                it.setCheckState(Qt.Unchecked)
        self.day_refs.blockSignals(False)

    def _base_day_changed(self, _index: int) -> None:
        self._hide_base_in_refs()
        self.redraw()

    def _set_extent(self) -> None:
        lo = hi = None
        for s in self.store.systems(self.serial, self.log_type.currentText()) if self.store else []:
            t = self.store.table(self.serial, self.log_type.currentText(), s)[TIME_COL]
            if len(t):
                lo = t.iloc[0] if lo is None else min(lo, t.iloc[0])
                hi = t.iloc[-1] if hi is None else max(hi, t.iloc[-1])
        self.time.blockSignals(True)
        self.time.set_extent(lo, hi)
        self.time.blockSignals(False)

    # ================================================================ lựa chọn
    def mode(self) -> int:
        return self.mode_group.checkedId()

    def selected_systems(self) -> list[str]:
        return [s for s, b in self.system_chips.items() if b.isChecked()]

    def selected_columns(self) -> list[str]:
        out = []
        for i in range(self.param_list.count()):
            it = self.param_list.item(i)
            if it.checkState() == Qt.Checked:
                out.append(it.data(Qt.UserRole))
        return out

    def selected_params(self) -> list[str]:
        return [param_name(c) for c in self.selected_columns()]

    def select_params(self, names: list[str]) -> None:
        self._busy = True
        for i in range(self.param_list.count()):
            it = self.param_list.item(i)
            it.setCheckState(Qt.Checked if param_name(it.data(Qt.UserRole)) in names else Qt.Unchecked)
        self._busy = False
        self.redraw()

    def _filter_params(self, text: str) -> None:
        q = text.strip().lower()
        for i in range(self.param_list.count()):
            it = self.param_list.item(i)
            it.setHidden(bool(q) and q not in it.text().lower())

    def _param_toggled(self, item: QListWidgetItem) -> None:
        if self._busy:
            return
        cols = self.selected_columns()
        if len(cols) > MAX_PANELS and item.checkState() == Qt.Checked:
            self.param_list.blockSignals(True)
            item.setCheckState(Qt.Unchecked)
            self.param_list.blockSignals(False)
            self.param_hint.setText(f"Chỉ vẽ tối đa {MAX_PANELS} thông số cùng lúc")
            return
        self.param_hint.setText("")
        self.redraw()

    def _mode_changed(self, _id: int, checked: bool) -> None:
        if not checked:
            return
        self._apply_mode_rules()
        self.redraw()

    def _apply_mode_rules(self) -> None:
        day = self.mode() == DAY_MODE
        self.day_widgets.setVisible(day)
        self.time_bar.setVisible(not day)
        self.show_events.setEnabled(not day)
        # So sánh ngày: chỉ một System
        self.sys_group.setExclusive(day)
        if day:
            chosen = self.selected_systems()
            keep = chosen[0] if chosen else next(iter(self.system_chips), None)
            for s, b in self.system_chips.items():
                b.blockSignals(True)
                b.setChecked(s == keep)
                b.blockSignals(False)

    def _time_changed(self) -> None:
        if not self._plots:
            return
        lo, hi = self.time.bounds()
        self._set_x_range(C.to_seconds(np.array([lo.to_datetime64()]))[0],
                          C.to_seconds(np.array([hi.to_datetime64()]))[0])

    def _set_x_range(self, x0: float, x1: float) -> None:
        if self.skip_night.isChecked() and self.mode() == TIME_MODE:
            x0, x1 = self.window.to_compressed(x0), self.window.to_compressed(x1)
        if self._plots and x1 > x0:
            self._plots[0].setXRange(x0, x1, padding=0.01)

    def show_event(self, ts: pd.Timestamp, around_s: float = 120) -> None:
        """Nhảy tới một thời điểm (từ trang Sự kiện): xem ±around_s giây và đánh dấu thời điểm đó."""
        self.focus_time = pd.Timestamp(ts)
        if self.mode() != TIME_MODE:
            self.mode_time.setChecked(True)
        if self.skip_night.isChecked() and not (6 <= self.focus_time.hour < 18):
            self.skip_night.setChecked(False)  # thời điểm ban đêm: phải hiện cả ban đêm
        self.redraw()
        self.time.blockSignals(True)
        self.time.set_range((self.focus_time - pd.Timedelta(seconds=around_s)).floor("s"),
                            (self.focus_time + pd.Timedelta(seconds=around_s)).ceil("s"))
        self.time._edited()  # chuyển sang 'Tùy chọn'
        self.time.blockSignals(False)
        self._time_changed()

    # ================================================================ vẽ
    def redraw(self, *_) -> None:
        if self._busy or not self.store:
            return
        self.canvas.clear()
        self._plots, self._vlines, self._curves, self._titles, self._units = [], [], [], [], []
        cols = self.selected_columns()
        systems = self.selected_systems()
        has = bool(cols and systems)
        self.empty_note.setVisible(not has)
        self.canvas.setVisible(has)
        if not has:
            return
        if self.mode() == DAY_MODE:
            self._draw_days(cols, systems[0])
        else:
            self._draw_time(cols, systems)
        self._update_titles(None)

    def _new_plot(self, row: int, axis: pg.AxisItem | None, last: bool) -> pg.PlotItem:
        p = self.canvas.addPlot(row=row, col=0, axisItems={"bottom": axis} if axis else None)
        p.showGrid(x=True, y=True, alpha=0.12)
        p.getAxis("left").setWidth(64)
        for name in ("left", "bottom"):
            ax = p.getAxis(name)
            ax.setPen(pg.mkPen(BORDER))
            ax.setTextPen(pg.mkPen(MUTED))
        if not last:
            p.getAxis("bottom").setStyle(showValues=False)
        if self._plots:
            p.setXLink(self._plots[0])
        p.setMenuEnabled(True)
        v = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen(MUTED, width=1, style=Qt.DotLine))
        v.setVisible(False)
        p.addItem(v, ignoreBounds=True)
        self._plots.append(p)
        self._vlines.append(v)
        return p

    def _axis(self, last: bool) -> pg.AxisItem:
        if self.mode() == DAY_MODE:
            return HourAxis("bottom")
        if self.skip_night.isChecked():
            return DayAxis(self.window)
        return TimeAxis()

    def _transform(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if self.skip_night.isChecked() and self.mode() == TIME_MODE:
            return self.window.compress(x, y)
        return x, y

    def _draw_time(self, cols: list[str], systems: list[str]) -> None:
        log_type = self.log_type.currentText()
        end = None
        if C.is_trig(log_type):  # bậc thang kéo tới cuối dữ liệu của thiết bị
            ends = [self.store.table(self.serial, lt, s)[TIME_COL].iloc[-1]
                    for lt in self.store.log_types(self.serial) for s in self.store.systems(self.serial, lt)
                    if len(self.store.table(self.serial, lt, s))]
            end = C.to_seconds(np.array([max(ends).to_datetime64()]))[0] if ends else None
        for row, col in enumerate(cols):
            p = self._new_plot(row, self._axis(row == len(cols) - 1), row == len(cols) - 1)
            curves = []
            for i, sy in enumerate(systems):
                df = self.store.table(self.serial, log_type, sy)
                if col not in df.columns or df.empty:
                    continue
                x, y = C.series_xy(df, col, log_type, end=end)
                x, y = self._transform(x, y)
                item = p.plot(x, y, pen=pg.mkPen(system_color(sy, i), width=2), connect="finite", name=sy)
                item.setDownsampling(auto=True, method="peak")
                item.setClipToView(True)
                curves.append((sy, x, y))
                if self.show_thresholds.isChecked():
                    self._draw_violations(p, df, col, log_type)
            self._curves.append(curves)
            self._titles.append(param_name(col))
            self._units.append(self.params.unit(col))
            if self.show_thresholds.isChecked():
                self._draw_threshold_lines(p, col, log_type)
            if self.show_events.isChecked():
                self._draw_events(p, systems)
            self._draw_focus(p)
            if self.skip_night.isChecked():
                self._draw_day_separators(p, curves)
        self._time_changed()

    def _draw_days(self, cols: list[str], system: str) -> None:
        log_type = self.log_type.currentText()
        base = self.day_base.currentData()
        refs = [self.day_refs.item(i).data(Qt.UserRole) for i in range(self.day_refs.count())
                if self.day_refs.item(i).checkState() == Qt.Checked]
        days = [base] + [d for d in refs if d != base] if base is not None else refs
        df_all = self.store.table(self.serial, log_type, system)
        for row, col in enumerate(cols):
            p = self._new_plot(row, self._axis(row == len(cols) - 1), row == len(cols) - 1)
            curves = []
            for i, day in enumerate(days):
                df = df_all[(df_all[TIME_COL] >= day) & (df_all[TIME_COL] < day + pd.Timedelta(days=1))]
                if df.empty or col not in df.columns:
                    continue
                x, y = C.series_xy(df, col, log_type)
                h = C.time_of_day(x)
                if self.skip_night.isChecked():
                    keep = (h >= 6) & (h <= 18)
                    h, y = h[keep], y[keep]
                width = 2.5 if i == 0 else 2
                item = p.plot(h, y, pen=pg.mkPen(SERIES[i % len(SERIES)], width=width), connect="finite",
                              name=f"{day:%d/%m}")
                item.setDownsampling(auto=True, method="peak")
                curves.append((f"{day:%d/%m}" + (" (gốc)" if i == 0 else ""), h, y))
            self._curves.append(curves)
            self._titles.append(param_name(col))
            self._units.append(self.params.unit(col))
            if self.show_thresholds.isChecked():
                self._draw_threshold_lines(p, col, log_type)
            p.setXRange(6 if self.skip_night.isChecked() else 0, 18 if self.skip_night.isChecked() else 24,
                        padding=0.01)

    # ---------- lớp phủ ----------
    def _thresholds_for(self, col: str, log_type: str) -> list[Threshold]:
        return [t for t in self.thresholds
                if t.parameter == param_name(col) and (t.log_type in (None, "", log_type))]

    def _draw_threshold_lines(self, p: pg.PlotItem, col: str, log_type: str) -> None:
        for t in self._thresholds_for(col, log_type):
            line = pg.InfiniteLine(pos=t.value, angle=0, movable=False,
                                   pen=pg.mkPen(THRESHOLD_COLOR, width=1.5, style=Qt.DashLine),
                                   label=f"Ngưỡng {t.op} {t.value:g}",
                                   labelOpts={"position": 0.02, "color": THRESHOLD_COLOR, "anchors": [(0, 1), (0, 1)]})
            p.addItem(line, ignoreBounds=True)

    def _draw_violations(self, p: pg.PlotItem, df: pd.DataFrame, col: str, log_type: str) -> None:
        for t in self._thresholds_for(col, log_type):
            v = violations(df, t)
            if v.empty:
                continue
            column = find_column(df, t.parameter)
            m = np.zeros(len(df), dtype=bool)
            times = df[TIME_COL].to_numpy()
            for s, e in zip(v["start"].to_numpy(), v["end"].to_numpy()):
                m |= (times >= s) & (times <= e)
            x = C.to_seconds(df[TIME_COL].to_numpy()[m])
            y = df[column].to_numpy(dtype="float64")[m]
            x, y = self._transform(x, y)
            p.plot(x, y, pen=None, symbol="o", symbolSize=8, symbolBrush=THRESHOLD_COLOR,
                   symbolPen=pg.mkPen("w", width=1.5))

    def _draw_events(self, p: pg.PlotItem, systems: list[str]) -> None:
        ev = self.events.get(self.serial)
        if ev is None or ev.empty:
            return
        m = (ev["kind"] == E.ERROR) & (ev["action"] == E.APPEAR) & ev["system"].isin(systems + ["APS"])
        times = np.unique(C.to_seconds(ev.loc[m, TIME_COL].to_numpy()))
        if self.skip_night.isChecked():
            times, _ = self.window.compress(times, np.zeros(len(times)))
            times = times[~np.isnan(times)]
        pen = pg.mkPen(QColor(EVENT_COLOR).lighter(130), width=1, style=Qt.DashLine)
        for x in times:
            p.addItem(pg.InfiniteLine(pos=float(x), angle=90, movable=False, pen=pen), ignoreBounds=True)

    def _draw_focus(self, p: pg.PlotItem) -> None:
        if self.focus_time is None:
            return
        x = C.to_seconds(np.array([self.focus_time.to_datetime64()]))[0]
        if self.skip_night.isChecked():
            x = self.window.to_compressed(x)
        p.addItem(pg.InfiniteLine(pos=x, angle=90, movable=False, pen=pg.mkPen(FOCUS_COLOR, width=2)),
                  ignoreBounds=True)

    def _draw_day_separators(self, p: pg.PlotItem, curves) -> None:
        xs = [c[1] for c in curves if len(c[1])]
        if not xs:
            return
        x0, x1 = min(float(np.nanmin(x)) for x in xs), max(float(np.nanmax(x)) for x in xs)
        for b in self.window.day_starts(x0, x1):
            p.addItem(pg.InfiniteLine(pos=b, angle=90, movable=False,
                                      pen=pg.mkPen(MUTED, width=1, style=Qt.DashDotLine)), ignoreBounds=True)

    # ---------- đọc giá trị khi rê chuột ----------
    def _mouse_moved(self, pos) -> None:
        if not self._plots:
            return
        x = None
        for p in self._plots:
            if p.sceneBoundingRect().contains(pos):
                x = p.vb.mapSceneToView(pos).x()
                break
        for v in self._vlines:
            v.setVisible(x is not None)
            if x is not None:
                v.setPos(x)
        self._update_titles(x)

    def _x_label(self, x: float) -> str:
        if self.mode() == DAY_MODE:
            return f"{int(x) % 24:02d}:{int((x % 1) * 60):02d}"
        real = self.window.to_real(x) if self.skip_night.isChecked() else x
        return C.from_seconds(real).strftime("%d/%m/%Y %H:%M:%S")

    def _update_titles(self, x: float | None) -> None:
        for p, curves, name, unit in zip(self._plots, self._curves, self._titles, self._units):
            head = f"<span style='color:{TEXT}; font-weight:600'>{name}</span>"
            if unit:
                head += f"<span style='color:{MUTED}'> ({unit})</span>"
            if x is not None:
                head += f"<span style='color:{MUTED}'>  ·  {self._x_label(x)}</span>"
            parts = []
            for i, (label, cx, cy) in enumerate(curves):
                color = SYSTEM_COLOR.get(label, SERIES[i % len(SERIES)]) if self.mode() == TIME_MODE \
                    else SERIES[i % len(SERIES)]
                val = ""
                if x is not None:
                    v = C.nearest_value(cx, cy, x)
                    val = f" <b>{v:.6g}</b>" if v is not None else " –"
                parts.append(f"<span style='color:{color}'>■</span>"
                             f"<span style='color:{TEXT}'> {label}{val}</span>")
            p.setTitle(head + "&nbsp;&nbsp;&nbsp;" + "&nbsp;&nbsp;&nbsp;".join(parts), justify="left", size="10pt")

    # ---------- lưu ảnh ----------
    def chart_title(self) -> str:
        """Dòng tiêu đề trên ảnh: thiết bị, Log Type, System và khoảng đang xem."""
        lt = self.log_type.currentText()
        if self.mode() == DAY_MODE:
            refs = [self.day_refs.item(i).text() for i in range(self.day_refs.count())
                    if self.day_refs.item(i).checkState() == Qt.Checked]
            sy = ", ".join(self.selected_systems())
            return (f"{self.serial}  ·  {lt}  ·  {sy}  ·  Ngày {self.day_base.currentText()}"
                    + (f" so với {', '.join(refs)}" if refs else ""))
        x0, x1 = self._plots[0].vb.viewRange()[0] if self._plots else (0, 0)
        return f"{self.serial}  ·  {lt}  ·  {self._x_label(x0)} → {self._x_label(x1)}"

    def chart_image(self) -> QImage:
        """Ảnh các khung biểu đồ, không có vạch rê chuột, kèm dòng tiêu đề ở trên."""
        for v in self._vlines:
            v.setVisible(False)
        self._update_titles(None)
        shot = self.canvas.grab().toImage()
        dpr = shot.devicePixelRatio()
        head = int(40 * dpr)
        img = QImage(shot.width(), shot.height() + head, QImage.Format_ARGB32)
        img.fill(QColor("white"))
        painter = QPainter(img)
        font = QFont(self.font())
        font.setPointSizeF(font.pointSizeF() * 1.1)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(TEXT))
        painter.drawText(int(12 * dpr), 0, shot.width() - int(24 * dpr), head, Qt.AlignVCenter | Qt.AlignLeft,
                         self.chart_title())
        painter.drawImage(0, head, shot)
        painter.end()
        img.setDevicePixelRatio(dpr)
        return img

    def save_png(self) -> None:
        if not self._plots:
            QMessageBox.information(self, "Chưa có biểu đồ", "Hãy chọn ít nhất một thông số để vẽ.")
            return
        name = f"{self.serial}_{self.log_type.currentText()}_{'_'.join(self.selected_params())}"
        path = ask_save_path(self, name, ("png",))
        if path is None:
            return
        if not self.chart_image().save(str(path), "PNG"):
            QMessageBox.warning(self, "Không lưu được", f"Không ghi được file:\n{path}")
            return
        show_saved(self, path)
