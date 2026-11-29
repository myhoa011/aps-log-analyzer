"""Tự kiểm tra bản đóng gói: APSLogAnalyzer.exe --smoke <folder log> [folder kết quả].

Mở app, nạp folder, vẽ biểu đồ, xuất XLSX + CSV + PNG rồi tự thoát. Mã thoát 0 = đạt.
Kết quả ghi vào nhật ký của app và file smoke.txt trong folder kết quả.
Dùng sau khi build để chắc bản .exe có đủ thư viện, config và icon (không cần ai bấm tay).
"""

from __future__ import annotations

import logging
import tempfile
import time
import traceback
from pathlib import Path

log = logging.getLogger(__name__)


def run(app, folder: str, out_dir: str | None = None) -> int:
    from aps_log_analyzer.export.tables import export_table
    from aps_log_analyzer.ui.main_window import CHART, MainWindow

    out = Path(out_dir or tempfile.mkdtemp(prefix="aps_smoke_"))
    out.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    ok = False
    try:
        win = MainWindow()
        win.show()
        win.load_page.set_folder(folder)
        t0 = time.perf_counter()
        win.load_page.btn_load.click()
        while win.result is None and time.perf_counter() - t0 < 120:
            app.processEvents()
            time.sleep(0.01)
        if win.result is None:
            raise RuntimeError("Nạp quá 120 giây hoặc bị lỗi")
        s = win.result.store
        lines.append(f"Nạp {len(s.reports)} file, {s.read_total} dòng, {time.perf_counter() - t0:.1f} s")
        lines.append(f"Sự kiện: {sum(len(e) for e in win.result.events.values())}")
        lines.append(f"Bảng mã: {len(win.book.tables)} bảng; ngưỡng: {len(win.chart_page.thresholds)}")
        win.go(CHART)
        app.processEvents()
        job = win.data_page.export_payload()
        export_table(job["df"], out / "data.xlsx", job["headers"], job["sheet"], job["info"])
        export_table(job["df"], out / "data.csv", job["headers"])
        win.chart_page.chart_image().save(str(out / "chart.png"), "PNG")
        sizes = {p.name: p.stat().st_size for p in out.iterdir() if p.suffix in (".xlsx", ".csv", ".png")}
        lines.append(f"File xuất: {sizes}")
        ok = len(sizes) == 3 and all(v > 0 for v in sizes.values()) and s.read_total > 0
        win.close()
    except Exception:  # noqa: BLE001 - mọi lỗi đều là 'không đạt'
        lines.append(traceback.format_exc())
    lines.insert(0, "ĐẠT" if ok else "KHÔNG ĐẠT")
    (out / "smoke.txt").write_text("\n".join(lines), encoding="utf-8")
    log.info("Tự kiểm tra: %s", " | ".join(lines))
    return 0 if ok else 1
