"""Self-test of the packaged app: APSLogAnalyzer.exe --smoke <log folder> [output folder].

Opens the app, loads the folder, draws charts, exports XLSX + CSV + PNG and exits. Exit code 0 = pass.
The result goes to the app log and to smoke.txt in the output folder.
Used after a build to make sure the .exe has all libraries, config and icons (no clicking needed).

When the folder has no logs (e.g. on GitHub Actions, where the sample logs are not available) only the
startup is checked: main window, code tables, parameters, thresholds, update config, icons and an export.
"""

from __future__ import annotations

import logging
import tempfile
import time
import traceback
from pathlib import Path

log = logging.getLogger(__name__)


def _full(app, win, folder: str, out: Path, lines: list[str]) -> bool:
    """Load the sample logs, plot, export XLSX/CSV/PNG."""
    from aps_log_analyzer.ui.main_window import CHART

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
    return len(sizes) == 3 and all(v > 0 for v in sizes.values()) and s.read_total > 0


def _startup_only(app, win, out: Path, lines: list[str]) -> bool:
    """No logs available: check that the packaged app starts and finds its config, icons and export libraries."""
    import pandas as pd

    from aps_log_analyzer.export.tables import export_table
    from aps_log_analyzer.ui.theme.style import ASSETS
    from aps_log_analyzer.update.release import UpdateConfig

    app.processEvents()
    icons = sorted(p.name for p in ASSETS.glob("*.svg"))
    groups = len(win.params.groups)
    lines.append("No sample logs: startup-only check")
    lines.append(f"Code tables: {len(win.book.tables)}; parameters: {len(win.params.params)}; groups: {groups}; "
                 f"thresholds: {len(win.chart_page.thresholds)}; icons: {len(icons)}; "
                 f"update repo: {UpdateConfig.load().repo or '-'}")
    df = pd.DataFrame({"time": pd.to_datetime(["2026-01-01 00:00:00.001"]), "VL1N/V": [230.5]})
    export_table(df, out / "data.xlsx")
    export_table(df, out / "data.csv")
    sizes = {p.name: p.stat().st_size for p in out.iterdir() if p.suffix in (".xlsx", ".csv")}
    lines.append(f"Exported files: {sizes}")
    return (len(win.book.tables) >= 5 and groups > 0 and "app.svg" in icons
            and len(sizes) == 2 and all(v > 0 for v in sizes.values()))


def run(app, folder: str, out_dir: str | None = None) -> int:
    from aps_log_analyzer.data.filenames import scan_folder
    from aps_log_analyzer.ui.main_window import MainWindow

    out = Path(out_dir or tempfile.mkdtemp(prefix="aps_smoke_"))
    out.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    ok = False
    try:
        win = MainWindow()
        win.show()
        has_logs = Path(folder).is_dir() and bool(scan_folder(folder)[0])
        ok = _full(app, win, folder, out, lines) if has_logs else _startup_only(app, win, out, lines)
        win.close()
    except Exception:  # noqa: BLE001 - any error means 'fail'
        lines.append(traceback.format_exc())
    lines.insert(0, "PASS" if ok else "FAIL")
    (out / "smoke.txt").write_text("\n".join(lines), encoding="utf-8")
    log.info("Self-test: %s", " | ".join(lines))
    return 0 if ok else 1
