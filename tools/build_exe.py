"""Đóng gói APS Log Analyzer thành folder chạy được trên Windows chưa cài Python (SPEC R10).

    python tools/build_exe.py            build + tự kiểm tra + nén zip
    python tools/build_exe.py --no-zip   chỉ build và tự kiểm tra

Kết quả:
    dist/APSLogAnalyzer/APSLogAnalyzer.exe   (PyInstaller dạng onedir, không dùng onefile để tránh bị diệt virus chặn)
    dist/APSLogAnalyzer/config/              bảng mã, đơn vị, ngưỡng: sửa được mà không cần build lại
    dist/APSLogAnalyzer-<phiên bản>-win64.zip
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ASSETS = SRC / "aps_log_analyzer" / "ui" / "theme" / "assets"
BUILD = ROOT / "build"
DIST = ROOT / "dist"
NAME = "APSLogAnalyzer"
GUIDE = ROOT / "docs" / "HUONG_DAN_SU_DUNG.pdf"  # tài liệu nằm ngoài git, có thì chép kèm

# Thư viện có trong môi trường nhưng app không dùng: bỏ ra cho bản build nhẹ hơn
EXCLUDES = ["tkinter", "matplotlib", "IPython", "scipy", "PyQt5", "PyQt6", "pytest", "_pytest", "pypdf",
            "docx", "markdown", "PIL", "OpenGL", "cupy", "numba", "h5py", "jupyter_client", "notebook"]


def make_icon() -> Path:
    """Vẽ app.ico (nhiều cỡ) từ app.svg bằng Qt."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QGuiApplication, QIcon

    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841 - Qt cần app để vẽ
    ico = BUILD / "app.ico"
    BUILD.mkdir(exist_ok=True)
    img = QIcon(str(ASSETS / "app.svg")).pixmap(QSize(256, 256)).toImage()
    if not img.save(str(ico), "ICO"):
        raise RuntimeError("Không tạo được app.ico")
    return ico


def pyinstaller(ico: Path) -> Path:
    import PyInstaller.__main__

    args = [str(SRC / "aps_log_analyzer" / "__main__.py"), "--name", NAME, "--onedir", "--windowed",
            "--noconfirm", "--clean", "--paths", str(SRC), "--icon", str(ico),
            "--add-data", f"{ASSETS}{os.pathsep}aps_log_analyzer/ui/theme/assets",
            "--distpath", str(DIST), "--workpath", str(BUILD / "pyinstaller"), "--specpath", str(BUILD)]
    for m in EXCLUDES:
        args += ["--exclude-module", m]
    PyInstaller.__main__.run(args)
    app_dir = DIST / NAME
    shutil.copytree(ROOT / "config", app_dir / "config", dirs_exist_ok=True)
    if GUIDE.exists():
        shutil.copy2(GUIDE, app_dir / GUIDE.name)
    return app_dir


def smoke(app_dir: Path) -> None:
    """Chạy chính file .exe vừa build với folder mẫu; dừng build nếu không đạt."""
    out = Path(tempfile.mkdtemp(prefix="aps_smoke_"))
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    t0 = time.perf_counter()
    code = subprocess.run([str(app_dir / f"{NAME}.exe"), "--smoke", str(ROOT / "samples"), str(out)],
                          env=env, timeout=300).returncode
    report = (out / "smoke.txt").read_text(encoding="utf-8") if (out / "smoke.txt").exists() else "(không có)"
    print(f"\n--- Tự kiểm tra bản .exe ({time.perf_counter() - t0:.1f} s, mã thoát {code}) ---\n{report}\n")
    if code != 0:
        sys.exit("Tự kiểm tra KHÔNG ĐẠT, xem báo cáo ở trên và nhật ký trong %LOCALAPPDATA%\\APSLogAnalyzer\\logs")


def folder_size(path: Path) -> float:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) / 1e6


def main() -> None:
    sys.path.insert(0, str(SRC))
    from aps_log_analyzer import __version__

    app_dir = pyinstaller(make_icon())
    print(f"Đã build: {app_dir}  ({folder_size(app_dir):.0f} MB)")
    smoke(app_dir)
    if "--no-zip" not in sys.argv:
        zip_base = DIST / f"{NAME}-{__version__}-win64"
        zip_path = shutil.make_archive(str(zip_base), "zip", DIST, NAME)
        print(f"Đã nén: {zip_path}  ({Path(zip_path).stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
