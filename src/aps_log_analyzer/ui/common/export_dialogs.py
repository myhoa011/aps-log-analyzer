"""Shared export UI: ask where to save, write in the background, report where the file went (SPEC R8)."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from aps_log_analyzer.export.naming import safe_filename
from aps_log_analyzer.ui.common.workers import TaskError, run_busy
from aps_log_analyzer.viewmodels.export_job import ExportJob

log = logging.getLogger(__name__)

FILTERS = {"xlsx": "Excel (*.xlsx)", "csv": "CSV, phân cách ';' (*.csv)", "png": "Ảnh PNG (*.png)"}


def settings() -> QSettings:
    return QSettings("APSLogAnalyzer", "APSLogAnalyzer")


def ask_save_path(parent: QWidget, default_name: str, kinds: tuple[str, ...] = ("xlsx", "csv")) -> Path | None:
    """Save dialog that remembers the last folder. Format follows the extension or the filter chosen."""
    st = settings()
    last = st.value("export_dir", str(Path.home() / "Documents"))
    start = str(Path(last) / f"{safe_filename(default_name)}.{kinds[0]}")
    path, chosen = QFileDialog.getSaveFileName(parent, "Lưu file", start, ";;".join(FILTERS[k] for k in kinds))
    if not path:
        return None
    p = Path(path)
    if p.suffix.lower().lstrip(".") not in kinds:
        kind = next((k for k in kinds if FILTERS[k] == chosen), kinds[0])
        p = p.with_name(p.name + f".{kind}")
    st.setValue("export_dir", str(p.parent))
    return p


def explain_error(parent: QWidget, path: Path, tb: str) -> None:
    log.error("Failed to save %s\n%s", path, tb)
    if "PermissionError" in tb:
        msg = (f"Không ghi được file:\n{path}\n\nFile có thể đang mở trong Excel hoặc folder không cho ghi. "
               "Hãy đóng file rồi thử lại, hoặc lưu vào chỗ khác.")
    else:
        msg = f"Không lưu được file:\n{path}\n\n{tb.strip().splitlines()[-1]}"
    QMessageBox.warning(parent, "Không lưu được", msg)


def open_path(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(str(path))  # noqa: S606 - open with the Windows default application
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def reveal_in_folder(path: Path) -> None:
    if sys.platform == "win32":
        subprocess.Popen(f'explorer /select,"{path}"')
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))


def show_saved(parent: QWidget, path: Path, detail: str = "") -> None:
    log.info("Saved %s %s", path, detail)
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Information)
    box.setWindowTitle("Đã lưu file")
    box.setText(f"Đã lưu file{(' (' + detail + ')') if detail else ''}:")
    box.setInformativeText(str(path))
    btn_open = box.addButton("Mở file", QMessageBox.ActionRole)
    btn_folder = box.addButton("Mở thư mục", QMessageBox.ActionRole)
    box.addButton("Đóng", QMessageBox.RejectRole)
    box.exec()
    if box.clickedButton() is btn_open:
        open_path(path)
    elif box.clickedButton() is btn_folder:
        reveal_in_folder(path)


def run_export(parent: QWidget, job: ExportJob, kinds: tuple[str, ...] = ("xlsx", "csv")) -> Path | None:
    """Whole export flow for one table: ask where to save -> write in the background -> report. Returns the path if saved."""
    if job.rows == 0:
        QMessageBox.information(parent, "Không có dữ liệu", "Bảng đang trống, không có gì để xuất.")
        return None
    path = ask_save_path(parent, job.name, kinds)
    if path is None:
        return None
    try:
        run_busy(parent, f"Đang lưu {job.rows:,} {job.noun}…", job.write, path)
    except TaskError as e:
        explain_error(parent, path, str(e))
        return None
    show_saved(parent, path, f"{job.rows:,} {job.noun}")
    return path
