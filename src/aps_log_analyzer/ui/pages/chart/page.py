"""Chart screen (SPEC R5, R6, R7).

Left: mode, Log Type, System, parameters, options. Right: stacked chart panels sharing the time axis;
same-quantity parameters share a panel (never two y axes in one panel).

Two modes:
- Time: the x axis is real time (or daytime only when 'Bỏ 18:00–06:00' is on).
- Day comparison: one System, days overlaid by hour of day (0-24 h).

This file only builds widgets, reads the selection into a ChartRequest and calls the renderer.
Panel data is computed in viewmodels/chart.py; drawing is in render.py; x axes are in axes.py.
"""

from __future__ import annotations

import pandas as pd
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout, QWidget)

from aps_log_analyzer.config import param_name
from aps_log_analyzer.data.store import DataStore
from aps_log_analyzer.domain.params import ParamBook
from aps_log_analyzer.domain.thresholds import Threshold, load_thresholds
from aps_log_analyzer.ui.common.export_dialogs import ask_save_path, show_saved
from aps_log_analyzer.ui.common.time_filter import TimeRangeFilter
from aps_log_analyzer.ui.common.widgets import chip, filter_label
from aps_log_analyzer.ui.pages.chart import render
from aps_log_analyzer.ui.pages.chart.axes import DayAxis, HourAxis, TimeAxis
from aps_log_analyzer.ui.theme.style import TEXT
from aps_log_analyzer.viewmodels import chart as vm
from aps_log_analyzer.viewmodels.chart import DAY_MODE, TIME_MODE, ChartRequest, PanelSpec
from aps_log_analyzer.viewmodels.palette import system_color

SYS_COLS = 3  # System buttons per row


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
        self.window = vm.DAY_WINDOW
        self.focus_time: pd.Timestamp | None = None
        self.panels: list[PanelSpec] = []  # data of the panels currently drawn
        self._plots: list[pg.PlotItem] = []
        self._vlines: list[pg.InfiniteLine] = []
        self._busy = False

        # ---------- left control panel ----------
        self.mode_time = chip("Theo thời gian")
        self.mode_day = chip("So sánh ngày")
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.mode_group.addButton(self.mode_time, TIME_MODE)
        self.mode_group.addButton(self.mode_day, DAY_MODE)
        self.mode_time.setChecked(True)
        self.mode_group.idToggled.connect(self._mode_changed)

        self.log_type = QComboBox()
        self.log_type.currentTextChanged.connect(self._log_type_changed)
        self.sys_box = QGridLayout()  # 3 buttons per row: room for APU 1…6 in the narrow panel
        self.sys_box.setSpacing(6)
        for c in range(SYS_COLS):
            self.sys_box.setColumnStretch(c, 1)
        self.sys_group = QButtonGroup(self)  # only used in day comparison (pick one)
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
        sl.addWidget(filter_label("Log Type"))
        sl.addWidget(self.log_type)
        sl.addWidget(filter_label("System"))
        sys_wrap = QWidget()
        sys_wrap.setLayout(self.sys_box)
        self.sys_box.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(sys_wrap)
        self.day_widgets = QWidget()
        dl = QVBoxLayout(self.day_widgets)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(6)
        dl.addWidget(filter_label("Ngày gốc"))
        dl.addWidget(self.day_base)
        dl.addWidget(filter_label("So với ngày"))
        dl.addWidget(self.day_refs)
        self.day_widgets.setVisible(False)
        sl.addWidget(self.day_widgets)
        sl.addWidget(filter_label(f"Thông số (tối đa {vm.MAX_PANELS} khung)"))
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

        # ---------- chart area ----------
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

    # ================================================================ input data
    def set_data(self, store: DataStore, events: dict[str, pd.DataFrame]) -> None:
        self.store, self.events = store, events
        self.serial = store.serials()[0] if store.serials() else ""
        self._busy = True
        self.log_type.clear()
        types = vm.plottable_log_types(store, self.serial)
        self.log_type.addItems(types)
        if vm.DEFAULT_LOG_TYPE in types:
            self.log_type.setCurrentText(vm.DEFAULT_LOG_TYPE)
        self._busy = False
        self._log_type_changed(self.log_type.currentText())

    def reload_thresholds(self) -> None:
        self.thresholds = load_thresholds()
        self.redraw()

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
            b = chip(s)
            b.setChecked(not prev_systems or s in prev_systems)
            b.setStyleSheet(f"QPushButton#chip:checked {{ border-color: {system_color(s, i)}; "
                            f"border-width: 2px; color: {TEXT}; }}")
            b.toggled.connect(self.redraw)
            self.sys_group.addButton(b)
            self.sys_box.addWidget(b, i // SYS_COLS, i % SYS_COLS)
            self.system_chips[s] = b
        if not any(b.isChecked() for b in self.system_chips.values()) and systems:
            self.system_chips[systems[0]].setChecked(True)

        prev_params = set(self.selected_params()) or set(vm.DEFAULT_PARAMS)
        self.param_list.clear()
        for col in vm.plottable_columns(self.store, self.serial, log_type):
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
        days = vm.days_of(self.store, self.serial, self.log_type.currentText())
        prev_base = self.day_base.currentData()
        self.day_base.blockSignals(True)
        self.day_refs.blockSignals(True)
        self.day_base.clear()
        self.day_refs.clear()
        base = prev_base if prev_base in days else (days[-1] if days else None)
        refs = vm.default_ref_days(days, base)
        for d in days:
            self.day_base.addItem(f"{d:%d/%m/%Y}", d)
            it = QListWidgetItem(f"{d:%d/%m/%Y}")
            it.setData(Qt.UserRole, d)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if d in refs else Qt.Unchecked)
            self.day_refs.addItem(it)
        if base is not None:
            self.day_base.setCurrentIndex(days.index(base))
        self.day_base.blockSignals(False)
        self.day_refs.blockSignals(False)
        self._hide_base_in_refs()

    def _hide_base_in_refs(self) -> None:
        """The base day is not listed under the comparison days."""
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
        lo, hi = self.store.time_extent(self.serial, self.log_type.currentText()) if self.store else (None, None)
        self.time.blockSignals(True)
        self.time.set_extent(lo, hi)
        self.time.blockSignals(False)

    # ================================================================ selection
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

    def checked_ref_days(self) -> list[pd.Timestamp]:
        return [self.day_refs.item(i).data(Qt.UserRole) for i in range(self.day_refs.count())
                if self.day_refs.item(i).checkState() == Qt.Checked]

    def request(self) -> ChartRequest:
        """Read the whole selection from the screen."""
        return ChartRequest(serial=self.serial, log_type=self.log_type.currentText(),
                            columns=self.selected_columns(), systems=self.selected_systems(), mode=self.mode(),
                            skip_night=self.skip_night.isChecked(), show_events=self.show_events.isChecked(),
                            show_thresholds=self.show_thresholds.isChecked(), base_day=self.day_base.currentData(),
                            ref_days=self.checked_ref_days(), focus_time=self.focus_time)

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
        if vm.panel_count(cols, self.params) > vm.MAX_PANELS and item.checkState() == Qt.Checked:
            self.param_list.blockSignals(True)
            item.setCheckState(Qt.Unchecked)
            self.param_list.blockSignals(False)
            self.param_hint.setText(f"Chỉ vẽ tối đa {vm.MAX_PANELS} khung cùng lúc")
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
        # Day comparison: one System only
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
        req = self.request()
        x0, x1 = vm.view_x(lo, req, self.window), vm.view_x(hi, req, self.window)
        if x1 > x0:
            self._plots[0].setXRange(x0, x1, padding=0.01)

    def show_event(self, ts: pd.Timestamp, around_s: float = 120) -> None:
        """Jump to a moment (from the Events page): show ±around_s seconds and mark that moment."""
        self.focus_time = pd.Timestamp(ts)
        if self.mode() != TIME_MODE:
            self.mode_time.setChecked(True)
        if self.skip_night.isChecked() and not vm.is_daytime(self.focus_time, self.window):
            self.skip_night.setChecked(False)  # night-time moment: the night must be shown
        self.redraw()
        self.time.blockSignals(True)
        self.time.set_range(*vm.focus_window(self.focus_time, around_s))
        self.time._edited()  # switch the picker to custom
        self.time.blockSignals(False)
        self._time_changed()

    # ================================================================ drawing
    def redraw(self, *_) -> None:
        if self._busy or not self.store:
            return
        self.canvas.clear()
        self._plots, self._vlines = [], []
        req = self.request()
        self.panels = vm.build_panels(self.store, self.events, self.thresholds, self.params, req, self.window)
        self.empty_note.setVisible(not req.can_draw)
        self.canvas.setVisible(req.can_draw)
        for row, spec in enumerate(self.panels):
            last = row == len(self.panels) - 1
            p, v = render.new_plot(self.canvas, row, self._axis(req), last, self._plots[0] if self._plots else None)
            render.draw_panel(p, spec)
            self._plots.append(p)
            self._vlines.append(v)
        self._update_titles(None)
        if req.mode == TIME_MODE:
            self._time_changed()

    def _axis(self, req: ChartRequest) -> pg.AxisItem:
        if req.mode == DAY_MODE:
            return HourAxis("bottom")
        if req.skip_night:
            return DayAxis(self.window)
        return TimeAxis()

    # ---------- read values on hover ----------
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

    def _update_titles(self, x: float | None) -> None:
        text = vm.x_label(x, self.mode(), self.skip_night.isChecked(), self.window) if x is not None else ""
        for p, spec in zip(self._plots, self.panels):
            render.set_title(p, spec, render.title_html(spec, x, text))

    # ---------- save image ----------
    def chart_title(self) -> str:
        """Title line on the image: device, Log Type, System and the visible range."""
        x0, x1 = self._plots[0].vb.viewRange()[0] if self._plots else (0, 0)
        refs = [f"{d:%d/%m/%Y}" for d in self.checked_ref_days()]
        return vm.chart_title(self.request(), x0, x1, self.day_base.currentText(), refs, self.window)

    def chart_image(self) -> QImage:
        """Image of the chart panels without the hover line, with a title line on top."""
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
        path = ask_save_path(self, vm.png_name(self.request()), ("png",))
        if path is None:
            return
        if not self.chart_image().save(str(path), "PNG"):
            QMessageBox.warning(self, "Không lưu được", f"Không ghi được file:\n{path}")
            return
        show_saved(self, path)
