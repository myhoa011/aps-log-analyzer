"""Self-test of the packaged app: APSLogAnalyzer.exe --smoke <log folder> [output folder].

Opens the app, loads the folder, draws charts, exports XLSX + CSV + PNG and exits. Exit code 0 = pass.
The result goes to the app log and to smoke.txt in the output folder.
Used after a build to make sure the .exe has all libraries, config and icons (no clicking needed).
"""

from __future__ import annotations

import logging
import tempfile
import time
import traceback
from pathlib import Path

log = logging.getLogger(__name__)


def run(app, folder: str, out_dir: str | None = None) -> int:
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
            raise RuntimeError("Loading took over 120 s or failed")
        s = win.result.store
        lines.append(f"Loaded {len(s.reports)} files, {s.read_total} rows, {time.perf_counter() - t0:.1f} s")
        lines.append(f"Events: {sum(len(e) for e in win.result.events.values())}")
        lines.append(f"Code tables: {len(win.book.tables)}; thresholds: {len(win.chart_page.thresholds)}")
        win.go(CHART)
        app.processEvents()
        job = win.data_page.export_job()
        job.write(out / "data.xlsx")
        job.write(out / "data.csv")
        win.chart_page.chart_image().save(str(out / "chart.png"), "PNG")
        sizes = {p.name: p.stat().st_size for p in out.iterdir() if p.suffix in (".xlsx", ".csv", ".png")}
        lines.append(f"Exported files: {sizes}")
        ok = len(sizes) == 3 and all(v > 0 for v in sizes.values()) and s.read_total > 0
        win.close()
    except Exception:  # noqa: BLE001 - any error means 'fail'
        lines.append(traceback.format_exc())
    lines.insert(0, "PASS" if ok else "FAIL")
    (out / "smoke.txt").write_text("\n".join(lines), encoding="utf-8")
    log.info("Self-test: %s", " | ".join(lines))
    return 0 if ok else 1
