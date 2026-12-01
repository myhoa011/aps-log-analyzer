"""Read the latest GitHub Release and compare versions.

Releases are created by GitHub Actions (.github/workflows/release.yml): tag 'v0.3.0' with the asset
'APSLogAnalyzer-0.3.0-win64.zip'. The repo (resources/update.json) must be public so the app can read it without a token.
Without Internet the check fails within a few seconds and the app carries on normally.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass

from aps_log_analyzer import __version__
from aps_log_analyzer.config import load_json

# APS_UPDATE_API is only for testing (points the app at a local fake server)
API = os.environ.get("APS_UPDATE_API", "https://api.github.com/repos/{repo}/releases/latest")
ASSET_RE = re.compile(r"^APSLogAnalyzer-[\d.]+-win64\.zip$")
USER_AGENT = "APSLogAnalyzer-Updater"  # GitHub requires a User-Agent; no personal data is sent
TIMEOUT_S = 6


@dataclass(frozen=True)
class UpdateConfig:
    repo: str  # "owner/repo" on GitHub
    check_on_start: bool = True

    @classmethod
    def load(cls) -> UpdateConfig:
        try:
            data = load_json("update.json")
        except FileNotFoundError:
            return cls("", False)
        return cls(str(data.get("repo", "")).strip(), bool(data.get("check_on_start", True)))

    @property
    def enabled(self) -> bool:
        return bool(re.fullmatch(r"[\w.-]+/[\w.-]+", self.repo))


@dataclass(frozen=True)
class Release:
    version: str  # "0.3.0"
    tag: str  # "v0.3.0"
    notes: str
    asset_name: str
    asset_url: str
    asset_size: int
    sha256: str | None  # GitHub reports 'digest: sha256:…' for assets; None if missing
    page_url: str


def parse_version(text: str) -> tuple[int, ...]:
    """'v0.10.2' -> (0, 10, 2). Non-numeric suffixes (e.g. '-beta') are ignored."""
    nums = re.findall(r"\d+", text.split("-", 1)[0])
    return tuple(int(n) for n in nums) or (0,)


def is_newer(candidate: str, current: str = __version__) -> bool:
    return parse_version(candidate) > parse_version(current)


def plain_notes(markdown: str) -> str:
    """Release notes (a CHANGELOG.md section) as plain text for a message box."""
    out = []
    for line in markdown.splitlines():
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line).replace("`", "")
        if line.startswith("#"):
            line = line.lstrip("#").strip()
        elif line.lstrip().startswith("- "):
            indent = len(line) - len(line.lstrip())
            line = " " * indent + "• " + line.lstrip()[2:]
        out.append(line.rstrip())
    return "\n".join(out).strip()


def parse_release(data: dict) -> Release | None:
    """GitHub API JSON -> Release; None for drafts / pre-releases or when there is no zip asset."""
    if data.get("draft") or data.get("prerelease"):
        return None
    asset = next((a for a in data.get("assets", []) if ASSET_RE.match(a.get("name", ""))), None)
    if asset is None:
        return None
    digest = asset.get("digest") or ""
    tag = data.get("tag_name", "")
    return Release(version=tag.lstrip("vV"), tag=tag, notes=(data.get("body") or "").strip(),
                   asset_name=asset["name"], asset_url=asset["browser_download_url"],
                   asset_size=int(asset.get("size", 0)),
                   sha256=digest.split(":", 1)[1].lower() if digest.startswith("sha256:") else None,
                   page_url=data.get("html_url", ""))


def fetch_latest(repo: str, timeout: float = TIMEOUT_S) -> Release | None:
    """Latest release of the repo. Raises on network errors or when there is no release (OSError, ValueError)."""
    req = urllib.request.Request(API.format(repo=repo),
                                 headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - fixed URL to api.github.com
        return parse_release(json.loads(resp.read().decode("utf-8")))


def check(config: UpdateConfig, current: str = __version__) -> Release | None:
    """A release newer than the running version, or None if this is already the latest."""
    rel = fetch_latest(config.repo)
    return rel if rel is not None and is_newer(rel.version, current) else None
