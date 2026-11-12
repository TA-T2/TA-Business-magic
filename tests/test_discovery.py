"""Tests for the discovery instrument-name filters."""
from src.discovery.inscode_finder import _is_option_name, _is_option_name_en


def test_is_option_name_accepts_persian_call_put_prefixes():
    assert _is_option_name("ضارش5000")
    assert _is_option_name("طفزر815")


def test_is_option_name_en_accepts_real_option_pattern():
    assert _is_option_name_en("ARZS-O-14030524")
    assert _is_option_name_en("PZAZ-O-14050824")


def test_is_option_name_en_rejects_non_option_funds():
    # Persian name starts with ض/ط but these are ETFs/funds, not options
    assert not _is_option_name_en("Tabiat10 MRB280531")
    assert not _is_option_name_en("Tala")
    assert not _is_option_name_en("TazminChari ETF-QR")
    assert not _is_option_name_en("")
    assert not _is_option_name_en(None)
