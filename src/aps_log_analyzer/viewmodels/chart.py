"""Logic màn hình Biểu đồ (SPEC R5, R6, R7): từ lựa chọn của người dùng ra dữ liệu từng khung vẽ. Không dùng Qt.

Màn hình đọc các ô chọn thành ChartRequest, gọi build_panels() để được danh sách PanelSpec
(mỗi thông số một khung), rồi phần vẽ (ui/pages/chart/render.py) chỉ việc đưa lên pyqtgraph.

Hai chế độ:
- Theo thời gian: trục x là giây thời gian thật, hoặc trục 'chỉ ban ngày' khi bỏ 18:00–06:00.
- So sánh ngày: một System, các ngày chồng lên nhau theo giờ trong ngày (0–24 h).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from aps_log_analyzer.analysis import events as E
from aps_log_analyzer.analysis import series as C
from aps_log_analyzer.analysis.day_window import DayWindow
from aps_log_analyzer.analysis.violations import violations
from aps_log_analyzer.config import param_name
from aps_log_analyzer.data.reader import TIME_COL
from aps_log_analyzer.data.store import DataStore
from aps_log_analyzer.domain.params import ParamBook
from aps_log_analyzer.domain.thresholds import Threshold, find_column
from aps_log_analyzer.viewmodels.palette import series_color, system_color

TIME_MODE, DAY_MODE = 0, 1
MAX_PANELS = 6
DEFAULT_PARAMS = ["VL1N", "Vdc"]
DEFAULT_LOG_TYPE = "APU Stat 10s"
NOT_PLOTTED = ("Error", "Err", "Warning")  # cột mã lỗi/cảnh báo: xem ở trang Sự kiện, không vẽ
DAY_WINDOW = DayWindow(6, 18)


# ---------------------------------------------------------------- lựa chọn có sẵn
def plottable_columns(store: DataStore, serial: str, log_type: str) -> list[str]:
    """Các cột vẽ được của một Log Type (bỏ cột thời gian và cột mã lỗi/cảnh báo)."""
    systems = store.systems(serial, log_type)
    if not systems:
        return []
    df = store.table(serial, log_type, systems[0])
    return [c for c in df.columns if c != TIME_COL and not param_name(c).startswith(NOT_PLOTTED)]


def plottable_log_types(store: DataStore, serial: str) -> list[str]:
    return [lt for lt in store.log_types(serial) if plottable_columns(store, serial, lt)]


def days_of(store: DataStore, serial: str, log_type: str) -> list[pd.Timestamp]:
    """Các ngày có dữ liệu của một Log Type (dùng cho 'So sánh ngày')."""
    return sorted({pd.Timestamp(d) for s in store.systems(serial, log_type)
                   for d in store.table(serial, log_type, s)[TIME_COL].dt.normalize().unique()})


def default_ref_days(days: list[pd.Timestamp], base: pd.Timestamp | None) -> list[pd.Timestamp]:
    """Mặc định so ngày gốc với tất cả các ngày còn lại."""
    return [d for d in days if d != base]


def to_x(ts: pd.Timestamp) -> float:
    return float(C.to_seconds(np.array([pd.Timestamp(ts).to_datetime64()]))[0])


# ---------------------------------------------------------------- dữ liệu vẽ
@dataclass
class ChartRequest:
    serial: str
    log_type: str
    columns: list[str]
    systems: list[str]
    mode: int = TIME_MODE
    skip_night: bool = False
    show_events: bool = True
    show_thresholds: bool = True
    base_day: pd.Timestamp | None = None
    ref_days: list[pd.Timestamp] = field(default_factory=list)
    focus_time: pd.Timestamp | None = None

    @property
    def compressed(self) -> bool:
        """Trục x đang là trục 'chỉ ban ngày' (chỉ có ở chế độ theo thời gian)."""
        return self.skip_night and self.mode == TIME_MODE

    @property
    def can_draw(self) -> bool:
        return bool(self.columns and self.systems)


@dataclass
class CurveSpec:
    label: str
    color: str
    width: float
    x: np.ndarray
    y: np.ndarray


@dataclass
class PanelSpec:
    """Một khung vẽ: một thông số, nhiều đường (System hoặc ngày) và các lớp phủ."""

    column: str
    title: str
    unit: str
    curves: list[CurveSpec] = field(default_factory=list)
    threshold_lines: list[tuple[float, str]] = field(default_factory=list)  # (giá trị, nhãn)
    markers: list[tuple[np.ndarray, np.ndarray]] = field(default_factory=list)  # điểm vượt ngưỡng
    event_xs: np.ndarray = field(default_factory=lambda: np.array([]))
    focus_x: float | None = None
    separators: list[float] = field(default_factory=list)  # ranh giới ngày trên trục 'chỉ ban ngày'
    x_range: tuple[float, float] | None = None  # chế độ so sánh ngày: cố định 0–24 h (hoặc 6–18 h)


def thresholds_for(thresholds: list[Threshold], column: str, log_type: str) -> list[Threshold]:
    return [t for t in thresholds if t.parameter == param_name(column) and t.log_type in (None, "", log_type)]


def _transform(x: np.ndarray, y: np.ndarray, req: ChartRequest, window: DayWindow) -> tuple[np.ndarray, np.ndarray]:
    return window.compress(x, y) if req.compressed else (x, y)


def _violation_points(df: pd.DataFrame, thr: Threshold) -> tuple[np.ndarray, np.ndarray] | None:
    v = violations(df, thr)
    if v.empty:
        return None
    column = find_column(df, thr.parameter)
    times = df[TIME_COL].to_numpy()
    m = np.zeros(len(df), dtype=bool)
    for s, e in zip(v["start"].to_numpy(), v["end"].to_numpy()):
        m |= (times >= s) & (times <= e)
    return C.to_seconds(times[m]), df[column].to_numpy(dtype="float64")[m]


def _error_times(events: pd.DataFrame | None, systems: list[str], req: ChartRequest, window: DayWindow) -> np.ndarray:
    """Thời điểm xuất hiện lỗi của các System đang chọn (và APS)."""
    if events is None or events.empty:
        return np.array([])
    m = (events["kind"] == E.ERROR) & (events["action"] == E.APPEAR) & events["system"].isin(systems + ["APS"])
    xs = np.unique(C.to_seconds(events.loc[m, TIME_COL].to_numpy()))
    if req.compressed:
        xs, _ = window.compress(xs, np.zeros(len(xs)))
        xs = xs[~np.isnan(xs)]
    return xs


def build_panels(store: DataStore, events: dict[str, pd.DataFrame], thresholds: list[Threshold],
                 params: ParamBook, req: ChartRequest, window: DayWindow = DAY_WINDOW) -> list[PanelSpec]:
    if not req.can_draw:
        return []
    if req.mode == DAY_MODE:
        return _day_panels(store, thresholds, params, req)
    return _time_panels(store, events, thresholds, params, req, window)


def _time_panels(store, events, thresholds, params, req: ChartRequest, window: DayWindow) -> list[PanelSpec]:
    end = None
    if C.is_trig(req.log_type):  # bậc thang kéo tới cuối dữ liệu của thiết bị
        _, last = store.time_extent(req.serial)
        end = to_x(last) if last is not None else None
    ev_x = _error_times(events.get(req.serial), req.systems, req, window) if req.show_events else np.array([])
    focus = None
    if req.focus_time is not None:
        focus = to_x(req.focus_time)
        focus = window.to_compressed(focus) if req.skip_night else focus
    panels = []
    for col in req.columns:
        p = PanelSpec(col, param_name(col), params.unit(col), event_xs=ev_x, focus_x=focus)
        for i, sy in enumerate(req.systems):
            df = store.table(req.serial, req.log_type, sy)
            if col not in df.columns or df.empty:
                continue
            x, y = C.series_xy(df, col, req.log_type, end=end)
            x, y = _transform(x, y, req, window)
            p.curves.append(CurveSpec(sy, system_color(sy, i), 2, x, y))
            if req.show_thresholds:
                for t in thresholds_for(thresholds, col, req.log_type):
                    pts = _violation_points(df, t)
                    if pts is not None:
                        p.markers.append(_transform(*pts, req, window))
        if req.show_thresholds:
            p.threshold_lines = [(t.value, f"Ngưỡng {t.op} {t.value:g}")
                                 for t in thresholds_for(thresholds, col, req.log_type)]
        if req.skip_night:
            xs = [c.x for c in p.curves if len(c.x)]
            if xs:
                x0 = min(float(np.nanmin(x)) for x in xs)
                x1 = max(float(np.nanmax(x)) for x in xs)
                p.separators = window.day_starts(x0, x1)
        panels.append(p)
    return panels


def _day_panels(store, thresholds, params, req: ChartRequest) -> list[PanelSpec]:
    system = req.systems[0]
    days = ([req.base_day] + [d for d in req.ref_days if d != req.base_day]) if req.base_day is not None \
        else list(req.ref_days)
    df_all = store.table(req.serial, req.log_type, system)
    x_range = (6.0, 18.0) if req.skip_night else (0.0, 24.0)
    panels = []
    for col in req.columns:
        p = PanelSpec(col, param_name(col), params.unit(col), x_range=x_range)
        for i, day in enumerate(days):
            df = df_all[(df_all[TIME_COL] >= day) & (df_all[TIME_COL] < day + pd.Timedelta(days=1))]
            if df.empty or col not in df.columns:
                continue
            x, y = C.series_xy(df, col, req.log_type)
            h = C.time_of_day(x)
            if req.skip_night:
                keep = (h >= 6) & (h <= 18)
                h, y = h[keep], y[keep]
            label = f"{day:%d/%m}" + (" (gốc)" if i == 0 else "")
            p.curves.append(CurveSpec(label, series_color(i), 2.5 if i == 0 else 2, h, y))
        if req.show_thresholds:
            p.threshold_lines = [(t.value, f"Ngưỡng {t.op} {t.value:g}")
                                 for t in thresholds_for(thresholds, col, req.log_type)]
        panels.append(p)
    return panels


# ---------------------------------------------------------------- trục, rê chuột, tiêu đề
def view_x(ts: pd.Timestamp, req: ChartRequest, window: DayWindow = DAY_WINDOW) -> float:
    """Vị trí trên trục x của một thời điểm thật (đổi sang trục 'chỉ ban ngày' nếu đang bật)."""
    x = to_x(ts)
    return window.to_compressed(x) if req.compressed else x


def x_label(x: float, mode: int, skip_night: bool, window: DayWindow = DAY_WINDOW) -> str:
    if mode == DAY_MODE:
        return f"{int(x) % 24:02d}:{int((x % 1) * 60):02d}"
    real = window.to_real(x) if skip_night else x
    return C.from_seconds(real).strftime("%d/%m/%Y %H:%M:%S")


def hover_values(panel: PanelSpec, x: float) -> list[tuple[CurveSpec, float | None]]:
    """Giá trị của từng đường tại vị trí con trỏ (điểm gần nhất phía trước)."""
    return [(c, C.nearest_value(c.x, c.y, x)) for c in panel.curves]


def focus_window(ts: pd.Timestamp, around_s: float = 120) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Khoảng xem quanh một thời điểm chọn từ trang Sự kiện."""
    ts = pd.Timestamp(ts)
    return (ts - pd.Timedelta(seconds=around_s)).floor("s"), (ts + pd.Timedelta(seconds=around_s)).ceil("s")


def is_daytime(ts: pd.Timestamp, window: DayWindow = DAY_WINDOW) -> bool:
    return window.start_h <= pd.Timestamp(ts).hour < window.end_h


def chart_title(req: ChartRequest, x0: float, x1: float, base_text: str = "", ref_texts: list[str] | None = None,
                window: DayWindow = DAY_WINDOW) -> str:
    """Dòng tiêu đề trên ảnh PNG: thiết bị, Log Type, System và khoảng đang xem."""
    if req.mode == DAY_MODE:
        refs = ref_texts or []
        return (f"{req.serial}  ·  {req.log_type}  ·  {', '.join(req.systems)}  ·  Ngày {base_text}"
                + (f" so với {', '.join(refs)}" if refs else ""))
    return (f"{req.serial}  ·  {req.log_type}  ·  {x_label(x0, req.mode, req.skip_night, window)}"
            f" → {x_label(x1, req.mode, req.skip_night, window)}")


def png_name(req: ChartRequest) -> str:
    return f"{req.serial}_{req.log_type}_{'_'.join(param_name(c) for c in req.columns)}"
