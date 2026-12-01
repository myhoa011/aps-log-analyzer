"""Download an update, verify it, extract it and replace the installed files.

Windows cannot overwrite a running .exe, so the new version replaces the files itself:
1. The running app downloads the zip to %LOCALAPPDATA%\\APSLogAnalyzer\\update\\<version>\\ and extracts it.
2. It starts the extracted new version with --apply-update <install folder> <pid> and exits.
3. The new version waits for the old app to exit, copies itself over the install folder (keeping the
   user's thresholds), restarts the app from the install folder and exits. On the next start the app
   deletes the temporary folder.
If copying fails half-way, the old version is restored.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

from aps_log_analyzer.update.release import USER_AGENT, Release

EXE = "APSLogAnalyzer.exe"
INTERNAL = "_internal"
KEEP = ("config/thresholds.json",)  # user data edited in the app: never overwritten by an update
CHUNK = 256 * 1024


class UpdateError(Exception):
    """Update error; the message is an explanation for the user (Vietnamese)."""


def staging_root() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "APSLogAnalyzer" / "update"


def installed_dir() -> Path | None:
    """Install folder (contains APSLogAnalyzer.exe); None when running from source."""
    if not getattr(sys, "frozen", False):
        return None
    return Path(sys.executable).resolve().parent


def can_write(folder: Path) -> bool:
    """Whether the app may write to its install folder (usually not under Program Files)."""
    probe = folder / ".aps_write_test"
    try:
        probe.write_bytes(b"")
        probe.unlink()
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- download and verify
def download(rel: Release, dest_dir: Path, progress: Callable[[int, int], None] | None = None,
             cancelled: Callable[[], bool] | None = None) -> Path:
    """Download the release zip; check size and SHA-256 (when GitHub provides it). Returns the file path."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = dest_dir / rel.asset_name
    part = path.with_suffix(".part")
    h = hashlib.sha256()
    done = 0
    req = urllib.request.Request(rel.asset_url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp, open(part, "wb") as out:  # noqa: S310
        total = int(resp.headers.get("Content-Length") or rel.asset_size or 0)
        while chunk := resp.read(CHUNK):
            if cancelled and cancelled():
                out.close()
                part.unlink(missing_ok=True)
                raise UpdateError("Đã hủy tải bản cập nhật.")
            out.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    if rel.asset_size and done != rel.asset_size:
        part.unlink(missing_ok=True)
        raise UpdateError(f"File tải về không đủ ({done:,} / {rel.asset_size:,} byte). Hãy thử lại.")
    if rel.sha256 and h.hexdigest() != rel.sha256:
        part.unlink(missing_ok=True)
        raise UpdateError("File tải về bị hỏng (mã kiểm tra SHA-256 không khớp). Hãy thử lại.")
    part.replace(path)
    return path


def extract(zip_path: Path, dest_dir: Path) -> Path:
    """Extract and return the folder that contains the new APSLogAnalyzer.exe."""
    dest_dir = dest_dir.resolve()
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():  # refuse zip entries that would land outside the target folder
            if not (dest_dir / name).resolve().is_relative_to(dest_dir):
                raise UpdateError(f"File cập nhật không hợp lệ: {name}")
        z.extractall(dest_dir)
    found = [p.parent for p in dest_dir.rglob(EXE)]
    if len(found) != 1 or not (found[0] / INTERNAL).is_dir():
        raise UpdateError("File cập nhật không chứa bản app hợp lệ.")
    return found[0]


# ---------------------------------------------------------------- thay file
def wait_for_exit(pid: int, timeout_s: float = 60) -> bool:
    """Wait for the old app process to exit (so its .exe is no longer locked)."""
    if pid <= 0:
        return True
    if sys.platform == "win32":
        import ctypes
        synchronize = 0x00100000
        handle = ctypes.windll.kernel32.OpenProcess(synchronize, False, pid)
        if not handle:
            return True  # process has already exited
        try:
            return ctypes.windll.kernel32.WaitForSingleObject(handle, int(timeout_s * 1000)) == 0
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)
        except OSError:
            return True
        time.sleep(0.2)
    return False


def apply_update(src: Path, dst: Path, keep: tuple[str, ...] = KEEP) -> None:
    """Copy the new version (src) over the install folder (dst). Restore the old version on failure."""
    if not (src / EXE).is_file() or not (src / INTERNAL).is_dir():
        raise UpdateError(f"Không thấy bản mới trong {src}")
    if not (dst / EXE).is_file():
        raise UpdateError(f"{dst} không phải folder cài APS Log Analyzer")
    saved = {rel: (dst / rel).read_bytes() for rel in keep if (dst / rel).is_file()}
    moved: list[tuple[Path, Path]] = []  # (old item, where it was moved aside)
    try:
        for name in (INTERNAL, EXE):  # move the old version aside instead of deleting it right away
            old, aside = dst / name, dst / f"{name}.old"
            if aside.is_dir():
                shutil.rmtree(aside)
            elif aside.exists():
                aside.unlink()
            old.rename(aside)
            moved.append((old, aside))
        for item in src.iterdir():
            target = dst / item.name
            if item.is_dir():
                shutil.copytree(item, target, dirs_exist_ok=True)
            else:
                shutil.copy2(item, target)
        for rel, data in saved.items():
            (dst / rel).write_bytes(data)
    except Exception:
        for old, aside in reversed(moved):
            if old.is_dir():
                shutil.rmtree(old, ignore_errors=True)
            elif old.exists():
                old.unlink()
            aside.rename(old)
        raise
    for _, aside in moved:
        if aside.is_dir():
            shutil.rmtree(aside, ignore_errors=True)
        else:
            aside.unlink(missing_ok=True)


def launch(exe: Path, *args: str) -> None:
    """Start an independent app process (it does not close with the current one)."""
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen([str(exe), *args], cwd=str(exe.parent), creationflags=flags, close_fds=True)  # noqa: S603


def start_handover(new_dir: Path, install_dir: Path) -> None:
    """Step 2: start the new version so it replaces the files after the current app exits."""
    launch(new_dir / EXE, "--apply-update", str(install_dir), str(os.getpid()))


def cleanup_staging(keep: Path | None = None) -> None:
    """Delete downloaded updates (called at startup; errors are ignored)."""
    root = staging_root()
    if not root.is_dir():
        return
    for d in root.iterdir():
        if keep is not None and keep.resolve().is_relative_to(d.resolve()):
            continue
        shutil.rmtree(d, ignore_errors=True)
