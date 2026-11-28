from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"


@pytest.fixture
def sample_day1() -> Path:
    """Log ngày 10/08/2026: chạy bình thường cả ngày."""
    return SAMPLES / "APS-000346_20260810_000000.csv"


@pytest.fixture
def sample_day2() -> Path:
    """Log ngày 11/08/2026: có sự cố lúc 13:29:32, file dừng lúc 13:46."""
    return SAMPLES / "APS-000346_20260811_000000.csv"
