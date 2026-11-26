from src.discovery.inscode_finder import _parse_strike_from_lval30


def test_parse_strike_from_tsetmc_full_name():
    assert _parse_strike_from_lval30("اختيارخ خودرو-900-1405/09/04") == 900
    assert _parse_strike_from_lval30("اختيارف فولاد-100000-1405/12/20") == 100000
    assert _parse_strike_from_lval30("") == 0
