"""Auto-update: read releases, compare versions, download and verify, extract, replace files, roll back on error."""

import hashlib
import shutil
import zipfile
from pathlib import Path

import pytest

from aps_log_analyzer.update import install as I
from aps_log_analyzer.update.release import Release, UpdateConfig, is_newer, parse_release, parse_version


def github_json(tag="v0.3.0", **kw):
    data = {"tag_name": tag, "draft": False, "prerelease": False, "body": "Gộp khung biểu đồ",
            "html_url": f"https://github.com/o/r/releases/tag/{tag}",
            "assets": [{"name": "notes.txt", "browser_download_url": "x", "size": 1},
                       {"name": f"APSLogAnalyzer-{tag[1:]}-win64.zip", "size": 1234, "digest": "sha256:ABCD",
                        "browser_download_url": f"https://github.com/o/r/releases/download/{tag}/a.zip"}]}
    data.update(kw)
    return data


def test_versions():
    assert parse_version("v0.10.2") == (0, 10, 2) and parse_version("1.0-beta") == (1, 0)
    assert is_newer("0.10.0", "0.9.9") and is_newer("v0.3.0", "0.2.0")
    assert not is_newer("0.2.0", "0.2.0") and not is_newer("0.1.9", "0.2.0")


def test_parse_release_picks_zip_and_digest():
    rel = parse_release(github_json())
    assert rel.version == "0.3.0" and rel.asset_name == "APSLogAnalyzer-0.3.0-win64.zip"
    assert rel.asset_size == 1234 and rel.sha256 == "abcd" and rel.notes == "Gộp khung biểu đồ"
    assert parse_release(github_json(draft=True)) is None
    assert parse_release(github_json(prerelease=True)) is None
    assert parse_release(github_json(assets=[])) is None


def test_config(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    (tmp_path / "APSLogAnalyzer").mkdir()
    (tmp_path / "APSLogAnalyzer" / "update.json").write_text(
        '{"repo": "owner/aps-log-analyzer", "check_on_start": false}', encoding="utf-8")
    cfg = UpdateConfig.load()
    assert cfg.enabled and cfg.repo == "owner/aps-log-analyzer" and not cfg.check_on_start
    assert not UpdateConfig("không hợp lệ").enabled and not UpdateConfig("").enabled


def test_shipped_config_is_valid(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert UpdateConfig.load().enabled


# ---------------------------------------------------------------- download, extract
def make_app(folder: Path, version: str) -> Path:
    """A fake app build: exe, _internal (with the shipped resources) and a user guide."""
    (folder / "_internal" / "aps_log_analyzer" / "resources").mkdir(parents=True)
    (folder / I.EXE).write_text(f"exe {version}")
    (folder / "_internal" / "lib.pyd").write_text(f"lib {version}")
    (folder / "_internal" / "aps_log_analyzer" / "resources" / "codes.json").write_text(f"codes {version}")
    (folder / "HUONG_DAN_SU_DUNG.pdf").write_text(f"guide {version}")
    return folder


def make_zip(tmp_path: Path, version: str) -> Path:
    src = make_app(tmp_path / "build" / "APSLogAnalyzer", version)
    zip_base = tmp_path / f"APSLogAnalyzer-{version}-win64"
    return Path(shutil.make_archive(str(zip_base), "zip", src.parent, src.name))


def release_for(zip_path: Path, sha256: str | None = "auto", size: int | None = None) -> Release:
    data = zip_path.read_bytes()
    return Release("0.3.0", "v0.3.0", "", zip_path.name, zip_path.as_uri(), len(data) if size is None else size,
                   hashlib.sha256(data).hexdigest() if sha256 == "auto" else sha256, "")


def test_download_checks_size_and_sha256(tmp_path):
    z = make_zip(tmp_path, "0.3.0")
    seen = []
    got = I.download(release_for(z), tmp_path / "dl", progress=lambda d, t: seen.append((d, t)))
    assert got.read_bytes() == z.read_bytes() and seen[-1][0] == z.stat().st_size
    with pytest.raises(I.UpdateError, match="SHA-256"):
        I.download(release_for(z, sha256="0" * 64), tmp_path / "dl2")
    with pytest.raises(I.UpdateError, match="không đủ"):
        I.download(release_for(z, size=10**9), tmp_path / "dl3")
    with pytest.raises(I.UpdateError, match="hủy"):
        I.download(release_for(z), tmp_path / "dl4", cancelled=lambda: True)
    assert not list((tmp_path / "dl2").glob("*")) and not list((tmp_path / "dl4").glob("*"))


def test_extract_finds_app_and_blocks_zip_slip(tmp_path):
    z = make_zip(tmp_path, "0.3.0")
    new_dir = I.extract(z, tmp_path / "x")
    assert (new_dir / I.EXE).read_text() == "exe 0.3.0"
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as zf:
        zf.writestr("../evil.txt", "x")
    with pytest.raises(I.UpdateError, match="không hợp lệ"):
        I.extract(bad, tmp_path / "y")


# ---------------------------------------------------------------- thay file
def test_apply_update_replaces_files(tmp_path):
    installed = make_app(tmp_path / "D" / "APSLogAnalyzer", "0.2.0")
    (installed / "_internal" / "old_only.pyd").write_text("old")
    (installed / "config").mkdir()  # 0.1.0 layout: left alone (thresholds migrate from here)
    (installed / "config" / "thresholds.json").write_text("user thresholds")
    new = make_app(tmp_path / "staging" / "APSLogAnalyzer", "0.3.0")
    I.apply_update(new, installed)
    assert (installed / I.EXE).read_text() == "exe 0.3.0"
    assert (installed / "_internal" / "lib.pyd").read_text() == "lib 0.3.0"
    assert not (installed / "_internal" / "old_only.pyd").exists()  # _internal is replaced entirely, not merged
    assert (installed / "_internal" / "aps_log_analyzer" / "resources" / "codes.json").read_text() == "codes 0.3.0"
    assert (installed / "HUONG_DAN_SU_DUNG.pdf").read_text() == "guide 0.3.0"
    assert (installed / "config" / "thresholds.json").read_text() == "user thresholds"
    assert not (installed / "_internal.old").exists() and not (installed / f"{I.EXE}.old").exists()


def test_apply_update_rolls_back_on_error(tmp_path, monkeypatch):
    installed = make_app(tmp_path / "D" / "APSLogAnalyzer", "0.2.0")
    new = make_app(tmp_path / "staging" / "APSLogAnalyzer", "0.3.0")

    def broken_copy(*a, **k):
        raise OSError("đĩa đầy")
    monkeypatch.setattr(I.shutil, "copy2", broken_copy)
    with pytest.raises(OSError):
        I.apply_update(new, installed)
    assert (installed / I.EXE).read_text() == "exe 0.2.0"
    assert (installed / "_internal" / "lib.pyd").read_text() == "lib 0.2.0"


def test_apply_update_refuses_wrong_folders(tmp_path):
    new = make_app(tmp_path / "new", "0.3.0")
    (tmp_path / "empty").mkdir()
    with pytest.raises(I.UpdateError):
        I.apply_update(new, tmp_path / "empty")
    with pytest.raises(I.UpdateError):
        I.apply_update(tmp_path / "empty", new)


def test_helpers(tmp_path, monkeypatch):
    assert I.can_write(tmp_path)
    assert I.wait_for_exit(0)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    (I.staging_root() / "0.3.0").mkdir(parents=True)
    (I.staging_root() / "0.4.0").mkdir()
    I.cleanup_staging(keep=I.staging_root() / "0.4.0" / "APSLogAnalyzer")
    assert [p.name for p in I.staging_root().iterdir()] == ["0.4.0"]
    assert I.installed_dir() is None  # running from source
