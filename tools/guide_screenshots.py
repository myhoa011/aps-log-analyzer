"""Take the screenshots used by the user guide (guide/img/). Needs the sample logs in samples/.

    python tools/guide_screenshots.py

Runs the app offscreen at 1320x820, walks through the main screens and saves one PNG per step.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "guide" / "img"
FAULT = "2026-08-11 13:29:32.389"  # moment shown on the chart screenshot


def main() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if sys.platform == "win32":
        os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")  # offscreen Qt needs the font folder
    sys.path.insert(0, str(ROOT / "src"))
    import pandas as pd
    from PySide6.QtWidgets import QApplication

    from aps_log_analyzer.ui.main_window import DATA, MainWindow
    from aps_log_analyzer.ui.theme.style import apply_style

    samples = ROOT / "samples"
    if not any(samples.glob("*.csv")):
        sys.exit("No sample logs in samples/ (see samples/README.md)")
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    apply_style(app)
    win = MainWindow()
    win.resize(1320, 820)
    win.show()

    def shot(name: str) -> None:
        app.processEvents()
        win.grab().save(str(OUT / name))
        print("saved", OUT / name)

    shot("1-chon-folder.png")
    win.load_page.set_folder(samples)
    shot("2-chon-thiet-bi.png")
    win.load_page.btn_load.click()
    t0 = time.time()
    while win.result is None and time.time() - t0 < 120:
        app.processEvents()
        time.sleep(0.01)
    events = win.events_page
    events.only_changes.setChecked(True)
    events.time.period.setCurrentIndex(2)  # the fault day
    shot("3-su-kien.png")
    events.reset_filters()
    win.show_event_on_chart(pd.Timestamp(FAULT))
    shot("4-bieu-do.png")
    chart = win.chart_page
    chart.mode_day.setChecked(True)
    shot("5-so-sanh-ngay.png")
    chart.mode_time.setChecked(True)
    for b in chart.system_chips.values():
        b.setChecked(True)
    win.go(DATA)
    shot("6-bang-du-lieu.png")


if __name__ == "__main__":
    main()
