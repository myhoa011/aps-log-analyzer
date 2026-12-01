"""OpState / error / warning code tables taken from the manual (SPEC R3)."""

from aps_log_analyzer.domain.codes import table_for


def test_codebook_sizes(book):
    assert len(book.tables["aps_error"]) == 51
    assert len(book.tables["apu_error"]) == 102  # the manual has no codes 15, 45, 55
    assert len(book.tables["aps_warning"]) == 62  # the manual has no codes 16-21
    assert book.describe("apu_error", 78) == "78 – Driver L3"
    assert book.describe("apu_error", 106) == "Mã 106 (chưa có mô tả)"
    assert book.describe("aps_opstate", 20000) == "Mã 20000 (chưa có mô tả)"
    assert book.describe("apu_opstate", 3020) == "3020 – MPPT current limit"


def test_table_for():
    assert table_for("APS", "error") == "aps_error"
    assert table_for("APU 3", "error") == "apu_error"
    assert table_for("APU 1", "opstate") == "apu_opstate"
