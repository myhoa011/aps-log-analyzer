"""Package APS Log Analyzer as a folder that runs on Windows without Python (SPEC R10).

    python tools/build_exe.py            build + self-test + zip
    python tools/build_exe.py --no-zip   build and self-test only

Output:
    dist/APSLogAnalyzer/APSLogAnalyzer.exe   (PyInstaller onedir; not onefile, which antivirus tools often block)
    dist/APSLogAnalyzer/config/              code tables, units, thresholds: editable without rebuilding
    dist/APSLogAnalyzer-<version>-win64.zip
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
GUIDE = ROOT / "docs" / "HUONG_DAN_SU_DUNG.pdf"  # user guide lives outside git; copied when present

# Libraries present in the environment but unused by the app: excluded for a smaller build
EXCLUDES = ["tkinter", "matplotlib", "IPython", "scipy", "PyQt5", "PyQt6", "pytest", "_pytest", "pypdf",
            "docx", "markdown", "PIL", "OpenGL", "cupy", "numba", "h5py", "jupyter_client", "notebook"]


def make_icon() -> Path:
    """Render app.ico (several sizes) from app.svg with Qt."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QGuiApplication, QIcon

    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841 - Qt needs an application object to render
    ico = BUILD / "app.ico"
    BUILD.mkdir(exist_ok=True)
    img = QIcon(str(ASSETS / "app.svg")).pixmap(QSize(256, 256)).toImage()
    if not img.save(str(ico), "ICO"):
        raise RuntimeError("Could not create app.ico")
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
    """Run the freshly built .exe on the sample folder; stop the build if it fails."""
    out = Path(tempfile.mkdtemp(prefix="aps_smoke_"))
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    t0 = time.perf_counter()
    code = subprocess.run([str(app_dir / f"{NAME}.exe"), "--smoke", str(ROOT / "samples"), str(out)],
                          env=env, timeout=300).returncode
    report = (out / "smoke.txt").read_text(encoding="utf-8") if (out / "smoke.txt").exists() else "(none)"
    print(f"\n--- Self-test of the .exe ({time.perf_counter() - t0:.1f} s, exit code {code}) ---\n{report}\n")
    if code != 0:
        sys.exit("Self-test FAILED; see the report above and the log in %LOCALAPPDATA%\\APSLogAnalyzer\\logs")


def folder_size(path: Path) -> float:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) / 1e6


def main() -> None:
    sys.path.insert(0, str(SRC))
    from aps_log_analyzer import __version__

    app_dir = pyinstaller(make_icon())
    print(f"Built: {app_dir}  ({folder_size(app_dir):.0f} MB)")
    smoke(app_dir)
    if "--no-zip" not in sys.argv:
        zip_base = DIST / f"{NAME}-{__version__}-win64"
        zip_path = shutil.make_archive(str(zip_base), "zip", DIST, NAME)
        print(f"Zipped: {zip_path}  ({Path(zip_path).stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
