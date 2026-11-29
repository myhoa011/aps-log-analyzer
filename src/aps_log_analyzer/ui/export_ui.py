"""Phần giao diện dùng chung khi xuất file: hỏi chỗ lưu, chạy ở luồng nền, báo đã lưu ở đâu (SPEC R8)."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEventLoop, QSettings, Qt, QThread, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QProgressDialog, QWidget

from aps_log_analyzer.export import safe_filename
from aps_log_analyzer.ui.worker import FuncWorker

log = logging.getLogger(__name__)

FILTERS = {"xlsx": "Excel (*.xlsx)", "csv": "CSV, phân cách ';' (*.csv)", "png": "Ảnh PNG (*.png)"}


def settings() -> QSettings:
    return QSettings("APSLogAnalyzer", "APSLogAnalyzer")


def ask_save_path(parent: QWidget, default_name: str, kinds: tuple[str, ...] = ("xlsx", "csv")) -> Path | None:
    """Hộp thoại Lưu file; nhớ folder lần trước. Định dạng theo đuôi file hoặc theo loại đã chọn trong hộp thoại."""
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


def run_busy(parent: QWidget, text: str, fn: Callable, *args, **kwargs):
    """Chạy fn ở luồng nền, hiện hộp 'Đang lưu…' nếu lâu hơn 0,3 giây. Lỗi trong fn được ném lại ở đây."""
    dlg = QProgressDialog(text, None, 0, 0, parent)
    dlg.setWindowTitle("Đang lưu")
    dlg.setWindowModality(Qt.WindowModal)
    dlg.setMinimumDuration(300)
    dlg.setCancelButton(None)
    out: dict = {}
    worker = FuncWorker(fn, *args, **kwargs)
    loop = QEventLoop()
    worker.finished.connect(lambda r: out.setdefault("result", r))
    worker.failed.connect(lambda tb: out.setdefault("error", tb))
    worker.finished.connect(loop.quit)
    worker.failed.connect(loop.quit)
    # Giữ worker và luồng tới khi luồng dừng hẳn, rồi mới để Python dọn (tránh xóa khi luồng còn chạy)
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        thread.start()
        loop.exec()
    finally:
        thread.quit()
        thread.wait()
        QApplication.restoreOverrideCursor()
        dlg.close()
    if "error" in out:
        raise ExportError(out["error"])
    return out.get("result")


class ExportError(Exception):
    """Lỗi khi xuất; nội dung là traceback từ luồng nền."""


def explain_error(parent: QWidget, path: Path, tb: str) -> None:
    log.error("Lỗi khi lưu %s\n%s", path, tb)
    if "PermissionError" in tb:
        msg = (f"Không ghi được file:\n{path}\n\nFile có thể đang mở trong Excel hoặc folder không cho ghi. "
               "Hãy đóng file rồi thử lại, hoặc lưu vào chỗ khác.")
    else:
        msg = f"Không lưu được file:\n{path}\n\n{tb.strip().splitlines()[-1]}"
    QMessageBox.warning(parent, "Không lưu được", msg)


def open_path(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(str(path))  # noqa: S606 - mở bằng ứng dụng mặc định của Windows
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def reveal_in_folder(path: Path) -> None:
    if sys.platform == "win32":
        subprocess.Popen(f'explorer /select,"{path}"')
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))


def show_saved(parent: QWidget, path: Path, detail: str = "") -> None:
    log.info("Đã lưu %s %s", path, detail)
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


def range_tag(lo, hi) -> str:
    """Phần thời gian trong tên file, vd 20260811-1327_20260811-1332."""
    if lo is None or hi is None:
        return ""
    return f"{lo:%Y%m%d-%H%M}_{hi:%Y%m%d-%H%M}"
