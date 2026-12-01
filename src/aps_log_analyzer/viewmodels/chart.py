"""Chart screen logic (SPEC R5, R6, R7): from the user's selection to the data of every panel. No Qt.

The screen reads its widgets into a ChartRequest and calls build_panels() to get a list of PanelSpec;
the renderer (ui/pages/chart/render.py) only puts them on pyqtgraph.

Each panel is a group of parameters measuring the same quantity (e.g. VL1N, VL2N, VL3N; groups are
declared in resources/parameters.json); ungrouped parameters get their own panel. Within a panel:
- several Systems (or days): colour by System / day, line style by parameter;
- one System (or one day): colour by parameter, solid lines.

Two modes:
- Time: the x axis is real-time seconds, or the daytime-only axis when 18:00-06:00 is hidden.
- Day comparison: one System, days overlaid by hour of day (0-24 h).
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
MAX_PANELS = 6  # maximum number of panels (a panel may hold several parameters of one group)
DEFAULT_PARAMS = ["VL1N", "VL2N", "VL3N", "Vdc"]
LINE_STYLES = ["solid", "dash", "dot", "dashdot"]  # line style of each parameter within a panel
DEFAULT_LOG_TYPE = "APU Stat 10s"
NOT_PLOTTED = ("Error", "Err", "Warning")  # error/warning code columns: shown on the Events page, not plotted
DAY_WINDOW = DayWindow(6, 18)


# ---------------------------------------------------------------- available choices
def plottable_columns(store: DataStore, serial: str, log_type: str) -> list[str]:
    """Plottable columns of a Log Type (no time column, no error/warning code columns)."""
    systems = store.systems(serial, log_type)
    if not systems:
        return []
    df = store.table(serial, log_type, systems[0])
    return [c for c in df.columns if c != TIME_COL and not param_name(c).startswith(NOT_PLOTTED)]


def plottable_log_types(store: DataStore, serial: str) -> list[str]:
    return [lt for lt in store.log_types(serial) if plottable_columns(store, serial, lt)]


def days_of(store: DataStore, serial: str, log_type: str) -> list[pd.Timestamp]:
    """Days with data for a Log Type (for day comparison)."""
    return sorted({pd.Timestamp(d) for s in store.systems(serial, log_type)
                   for d in store.table(serial, log_type, s)[TIME_COL].dt.normalize().unique()})


def default_ref_days(days: list[pd.Timestamp], base: pd.Timestamp | None) -> list[pd.Timestamp]:
    """By default compare the base day with all other days."""
    return [d for d in days if d != base]


def panel_count(columns: list[str], params: ParamBook) -> int:
    """Number of panels for the selected columns (same-group columns share a panel)."""
    return len(params.group_columns(columns))


def to_x(ts: pd.Timestamp) -> float:
    return float(C.to_seconds(np.array([pd.Timestamp(ts).to_datetime64()]))[0])


# ---------------------------------------------------------------- panel data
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
        """The x axis is the daytime-only axis (time mode only)."""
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
    series: str = ""  # System (time mode) or day (day comparison)
    param: str = ""  # parameter name, e.g. VL1N
    style: str = "solid"  # one of LINE_STYLES


@dataclass
class PanelSpec:
    """One chart panel: a group of same-quantity parameters (or one parameter), many lines and overlays."""

    columns: list[str]
    title: str  # group name, or the parameter name when the panel has a single parameter
    unit: str
    params: list[str] = field(default_factory=list)  # parameter names in the panel, in order
    styles: dict[str, str] = field(default_factory=dict)  # parameter -> line style
    color_by_param: bool = False  # True: colour by parameter (only one System / one day)
    curves: list[CurveSpec] = field(default_factory=list)
    threshold_lines: list[tuple[float, str]] = field(default_factory=list)  # (value, label)
    markers: list[tuple[np.ndarray, np.ndarray]] = field(default_factory=list)  # points above/below a threshold
    event_xs: np.ndarray = field(default_factory=lambda: np.array([]))
    focus_x: float | None = None
    separators: list[float] = field(default_factory=list)  # day boundaries on the daytime-only axis
    x_range: tuple[float, float] | None = None  # day comparison: fixed 0-24 h (or 6-18 h)


def thresholds_for(thresholds: list[Threshold], column: str, log_type: str) -> list[Threshold]:
    return [t for t in thresholds if t.parameter == param_name(column) and t.log_type in (None, "", log_type)]


def _new_panel(group: str | None, cols: list[str], n_series: int, params: ParamBook, **kw) -> PanelSpec:
    names = [param_name(c) for c in cols]
    by_param = len(cols) > 1 and n_series == 1
    styles = {n: ("solid" if by_param or len(cols) == 1 else LINE_STYLES[j % len(LINE_STYLES)])
              for j, n in enumerate(names)}
    return PanelSpec(cols, group if group and len(cols) > 1 else names[0], params.unit(cols[0]),
                     params=names, styles=styles, color_by_param=by_param, **kw)


def _curve(p: PanelSpec, col: str, series: str, series_color_: str, width: float, x, y) -> CurveSpec:
    """One line in a panel: coloured by series or by parameter, with a label that tells it apart."""
    name = param_name(col)
    if p.color_by_param:
        color, label = series_color(p.params.index(name)), name
    else:
        color, label = series_color_, (series if len(p.params) == 1 else f"{series} · {name}")
    return CurveSpec(label, color, width, x, y, series=series, param=name, style=p.styles[name])


def _threshold_lines(thresholds: list[Threshold], cols: list[str], log_type: str) -> list[tuple[float, str]]:
    lines: list[tuple[float, str]] = []
    for col in cols:
        for t in thresholds_for(thresholds, col, log_type):
            item = (t.value, f"Ngưỡng {t.op} {t.value:g}")
            if item not in lines:  # VL1N, VL2N, VL3N share the 260 V threshold: draw it once
                lines.append(item)
    return lines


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
    """Times when errors appeared for the selected Systems (and APS)."""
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
    if C.is_trig(req.log_type):  # steps extend to the end of the device's data
        _, last = store.time_extent(req.serial)
        end = to_x(last) if last is not None else None
    ev_x = _error_times(events.get(req.serial), req.systems, req, window) if req.show_events else np.array([])
    focus = None
    if req.focus_time is not None:
        focus = to_x(req.focus_time)
        focus = window.to_compressed(focus) if req.skip_night else focus
    panels = []
    for group, cols in params.group_columns(req.columns):
        p = _new_panel(group, cols, len(req.systems), params, event_xs=ev_x, focus_x=focus)
        for i, sy in enumerate(req.systems):
            df = store.table(req.serial, req.log_type, sy)
            if df.empty:
                continue
            for col in cols:
                if col not in df.columns:
                    continue
                x, y = C.series_xy(df, col, req.log_type, end=end)
                x, y = _transform(x, y, req, window)
                p.curves.append(_curve(p, col, sy, system_color(sy, i), 2, x, y))
                if req.show_thresholds:
                    for t in thresholds_for(thresholds, col, req.log_type):
                        pts = _violation_points(df, t)
                        if pts is not None:
                            p.markers.append(_transform(*pts, req, window))
        if req.show_thresholds:
            p.threshold_lines = _threshold_lines(thresholds, cols, req.log_type)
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
    for group, cols in params.group_columns(req.columns):
        p = _new_panel(group, cols, len(days), params, x_range=x_range)
        for i, day in enumerate(days):
            df = df_all[(df_all[TIME_COL] >= day) & (df_all[TIME_COL] < day + pd.Timedelta(days=1))]
            if df.empty:
                continue
            label = f"{day:%d/%m}" + (" (gốc)" if i == 0 else "")
            for col in cols:
                if col not in df.columns:
                    continue
                x, y = C.series_xy(df, col, req.log_type)
                h = C.time_of_day(x)
                if req.skip_night:
                    keep = (h >= 6) & (h <= 18)
                    h, y = h[keep], y[keep]
                p.curves.append(_curve(p, col, label, series_color(i), 2.5 if i == 0 else 2, h, y))
        if req.show_thresholds:
            p.threshold_lines = _threshold_lines(thresholds, cols, req.log_type)
        panels.append(p)
    return panels


# ---------------------------------------------------------------- axis, hover, title
def view_x(ts: pd.Timestamp, req: ChartRequest, window: DayWindow = DAY_WINDOW) -> float:
    """x position of a real timestamp (converted to the daytime-only axis when active)."""
    x = to_x(ts)
    return window.to_compressed(x) if req.compressed else x


def x_label(x: float, mode: int, skip_night: bool, window: DayWindow = DAY_WINDOW) -> str:
    if mode == DAY_MODE:
        return f"{int(x) % 24:02d}:{int((x % 1) * 60):02d}"
    real = window.to_real(x) if skip_night else x
    return C.from_seconds(real).strftime("%d/%m/%Y %H:%M:%S")


def hover_values(panel: PanelSpec, x: float) -> list[tuple[CurveSpec, float | None]]:
    """Value of every line at the cursor (nearest point at or before it)."""
    return [(c, C.nearest_value(c.x, c.y, x)) for c in panel.curves]


def legend(panel: PanelSpec, x: float | None = None) -> list[tuple[str, str, list[float | None]]]:
    """Panel legend: (colour, label, values at the cursor in parameter order).

    Colour by parameter: one entry per parameter. Colour by System / day: one entry per System / day,
    with the parameter values side by side (e.g. 'APU 1  382 / 380 / 381').
    """
    values = hover_values(panel, x) if x is not None else [(c, None) for c in panel.curves]
    if panel.color_by_param or len(panel.params) == 1:
        return [(c.color, c.label, [v]) for c, v in values]
    out: dict[str, tuple[str, dict[str, float | None]]] = {}
    for c, v in values:
        out.setdefault(c.series, (c.color, {}))[1][c.param] = v
    return [(color, series, [vals.get(n) for n in panel.params]) for series, (color, vals) in out.items()]


def focus_window(ts: pd.Timestamp, around_s: float = 120) -> tuple[pd.Timestamp, pd.Timestamp]:
    """View range around a moment picked on the Events page."""
    ts = pd.Timestamp(ts)
    return (ts - pd.Timedelta(seconds=around_s)).floor("s"), (ts + pd.Timedelta(seconds=around_s)).ceil("s")


def is_daytime(ts: pd.Timestamp, window: DayWindow = DAY_WINDOW) -> bool:
    return window.start_h <= pd.Timestamp(ts).hour < window.end_h


def chart_title(req: ChartRequest, x0: float, x1: float, base_text: str = "", ref_texts: list[str] | None = None,
                window: DayWindow = DAY_WINDOW) -> str:
    """Title line of the PNG image: device, Log Type, System and the visible range."""
    if req.mode == DAY_MODE:
        refs = ref_texts or []
        return (f"{req.serial}  ·  {req.log_type}  ·  {', '.join(req.systems)}  ·  Ngày {base_text}"
                + (f" so với {', '.join(refs)}" if refs else ""))
    return (f"{req.serial}  ·  {req.log_type}  ·  {x_label(x0, req.mode, req.skip_night, window)}"
            f" → {x_label(x1, req.mode, req.skip_night, window)}")


def png_name(req: ChartRequest) -> str:
    return f"{req.serial}_{req.log_type}_{'_'.join(param_name(c) for c in req.columns)}"
