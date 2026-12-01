"""Shared fixtures: sample files, code book, loaded sample data (loaded once per test session)."""

import os
import tempfile
from pathlib import Path

import pytest

# Tests never read or write the real user folder (%LOCALAPPDATA%\APSLogAnalyzer): use a temp folder.
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="aps_test_lad_")

from aps_log_analyzer.analysis.events import events_for_device
from aps_log_analyzer.data.filenames import scan_folder
from aps_log_analyzer.data.store import DataStore
from aps_log_analyzer.domain.codes import CodeBook
from aps_log_analyzer.domain.params import ParamBook

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"
SERIAL = "APS-000346"
SAMPLE_FILES = ("APS-000346_20260810_000000.csv", "APS-000346_20260811_000000.csv")
# The sample logs are real device data and are not in git: tests that need them are skipped when absent
# (e.g. on GitHub Actions). Put the two files in samples/ to run the full suite locally.
HAVE_SAMPLES = all((SAMPLES / name).is_file() for name in SAMPLE_FILES)
NEEDS_SAMPLES = {"sample_day1", "sample_day2", "loaded_store", "loaded_events", "loaded", "win"}


def pytest_configure(config):
    config.addinivalue_line("markers", "samples: needs the sample logs in samples/ (not in git)")


def pytest_collection_modifyitems(config, items):
    if HAVE_SAMPLES:
        return
    skip = pytest.mark.skip(reason="sample logs not available (samples/ is not in git)")
    for item in items:
        if NEEDS_SAMPLES & set(getattr(item, "fixturenames", ())) or item.get_closest_marker("samples"):
            item.add_marker(skip)


@pytest.fixture
def sample_day1() -> Path:
    """Log of 10/08/2026: normal operation all day."""
    return SAMPLES / "APS-000346_20260810_000000.csv"


@pytest.fixture
def sample_day2() -> Path:
    """Log of 11/08/2026: fault at 13:29:32, the file stops at 13:46."""
    return SAMPLES / "APS-000346_20260811_000000.csv"


@pytest.fixture(scope="session")
def book() -> CodeBook:
    return CodeBook.load()


@pytest.fixture(scope="session")
def params() -> ParamBook:
    return ParamBook.load()


@pytest.fixture(scope="session")
def loaded_store() -> DataStore:
    """The 2 sample files loaded. Do not modify the data in tests (shared by the whole session)."""
    files, _ = scan_folder(SAMPLES)
    s = DataStore()
    s.load(files)
    return s


@pytest.fixture(scope="session")
def loaded_events(loaded_store, book) -> dict:
    return {s: events_for_device(loaded_store, s, book) for s in loaded_store.serials()}
