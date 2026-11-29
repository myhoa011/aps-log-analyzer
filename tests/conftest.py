"""Fixture dùng chung: file mẫu, bảng mã, dữ liệu mẫu đã nạp (nạp một lần cho cả lượt chạy test)."""

from pathlib import Path

import pytest

from aps_log_analyzer.analysis.events import events_for_device
from aps_log_analyzer.data.filenames import scan_folder
from aps_log_analyzer.data.store import DataStore
from aps_log_analyzer.domain.codes import CodeBook
from aps_log_analyzer.domain.params import ParamBook

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"
SERIAL = "APS-000346"


@pytest.fixture
def sample_day1() -> Path:
    """Log ngày 10/08/2026: chạy bình thường cả ngày."""
    return SAMPLES / "APS-000346_20260810_000000.csv"


@pytest.fixture
def sample_day2() -> Path:
    """Log ngày 11/08/2026: có sự cố lúc 13:29:32, file dừng lúc 13:46."""
    return SAMPLES / "APS-000346_20260811_000000.csv"


@pytest.fixture(scope="session")
def book() -> CodeBook:
    return CodeBook.load()


@pytest.fixture(scope="session")
def params() -> ParamBook:
    return ParamBook.load()


@pytest.fixture(scope="session")
def loaded_store() -> DataStore:
    """2 file mẫu đã nạp. Không sửa dữ liệu trong test (dùng chung cho cả lượt chạy)."""
    files, _ = scan_folder(SAMPLES)
    s = DataStore()
    s.load(files)
    return s


@pytest.fixture(scope="session")
def loaded_events(loaded_store, book) -> dict:
    return {s: events_for_device(loaded_store, s, book) for s in loaded_store.serials()}
