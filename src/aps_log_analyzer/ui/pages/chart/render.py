"""Vẽ PanelSpec (viewmodels/chart.py) lên pyqtgraph. Chỉ hiển thị, không tính toán dữ liệu."""

from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from aps_log_analyzer.ui.theme.style import BORDER, MUTED, TEXT
from aps_log_analyzer.viewmodels.chart import PanelSpec, hover_values
from aps_log_analyzer.viewmodels.palette import EVENT_COLOR, FOCUS_COLOR, THRESHOLD_COLOR

# Tắt khử răng cưa: với vài chục nghìn điểm, bật lên làm mỗi lần phóng to mất ~1,5 s thay vì ~0,1 s (SPEC R5)
pg.setConfigOptions(antialias=False, background="w", foreground=MUTED)


def new_plot(canvas: pg.GraphicsLayoutWidget, row: int, axis: pg.AxisItem, last: bool,
             link_to: pg.PlotItem | None) -> tuple[pg.PlotItem, pg.InfiniteLine]:
    """Một khung trống có lưới, trục và vạch dọc (ẩn) để đọc giá trị khi rê chuột."""
    p = canvas.addPlot(row=row, col=0, axisItems={"bottom": axis})
    p.showGrid(x=True, y=True, alpha=0.12)
    p.getAxis("left").setWidth(64)
    for name in ("left", "bottom"):
        ax = p.getAxis(name)
        ax.setPen(pg.mkPen(BORDER))
        ax.setTextPen(pg.mkPen(MUTED))
    if not last:  # chỉ khung dưới cùng hiện nhãn thời gian
        p.getAxis("bottom").setStyle(showValues=False)
    if link_to is not None:
        p.setXLink(link_to)
    p.setMenuEnabled(True)
    v = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen(MUTED, width=1, style=Qt.DotLine))
    v.setVisible(False)
    p.addItem(v, ignoreBounds=True)
    return p, v


def draw_panel(p: pg.PlotItem, spec: PanelSpec) -> None:
    for c in spec.curves:
        item = p.plot(c.x, c.y, pen=pg.mkPen(c.color, width=c.width), connect="finite", name=c.label)
        item.setDownsampling(auto=True, method="peak")  # giảm điểm nhưng giữ đỉnh (SPEC R5)
        if spec.x_range is None:  # chỉ chế độ theo thời gian mới cắt theo vùng nhìn (như bản trước)
            item.setClipToView(True)
    for x, y in spec.markers:
        p.plot(x, y, pen=None, symbol="o", symbolSize=8, symbolBrush=THRESHOLD_COLOR,
               symbolPen=pg.mkPen("w", width=1.5))
    for value, label in spec.threshold_lines:
        p.addItem(pg.InfiniteLine(pos=value, angle=0, movable=False,
                                  pen=pg.mkPen(THRESHOLD_COLOR, width=1.5, style=Qt.DashLine), label=label,
                                  labelOpts={"position": 0.02, "color": THRESHOLD_COLOR, "anchors": [(0, 1), (0, 1)]}),
                  ignoreBounds=True)
    event_pen = pg.mkPen(QColor(EVENT_COLOR).lighter(130), width=1, style=Qt.DashLine)
    for x in spec.event_xs:
        p.addItem(pg.InfiniteLine(pos=float(x), angle=90, movable=False, pen=event_pen), ignoreBounds=True)
    if spec.focus_x is not None:
        p.addItem(pg.InfiniteLine(pos=spec.focus_x, angle=90, movable=False, pen=pg.mkPen(FOCUS_COLOR, width=2)),
                  ignoreBounds=True)
    for b in spec.separators:
        p.addItem(pg.InfiniteLine(pos=b, angle=90, movable=False,
                                  pen=pg.mkPen(MUTED, width=1, style=Qt.DashDotLine)), ignoreBounds=True)
    if spec.x_range is not None:
        p.setXRange(*spec.x_range, padding=0.01)


def title_html(spec: PanelSpec, x: float | None, x_text: str = "") -> str:
    """Tiêu đề khung: tên, đơn vị, chú thích màu; khi rê chuột thì thêm thời điểm và giá trị từng đường."""
    head = f"<span style='color:{TEXT}; font-weight:600'>{spec.title}</span>"
    if spec.unit:
        head += f"<span style='color:{MUTED}'> ({spec.unit})</span>"
    if x is not None:
        head += f"<span style='color:{MUTED}'>  ·  {x_text}</span>"
    parts = []
    values = hover_values(spec, x) if x is not None else [(c, None) for c in spec.curves]
    for c, v in values:
        val = "" if x is None else (f" <b>{v:.6g}</b>" if v is not None else " –")
        parts.append(f"<span style='color:{c.color}'>■</span><span style='color:{TEXT}'> {c.label}{val}</span>")
    return head + "&nbsp;&nbsp;&nbsp;" + "&nbsp;&nbsp;&nbsp;".join(parts)
