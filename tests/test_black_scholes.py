"""Tests for the Black-Scholes pricing module."""
from src.pricing.black_scholes import implied_volatility, price_and_greeks


def test_call_price_matches_textbook_reference():
    # S=100, K=100, T=1y, r=5%, vol=20% -> classic reference values
    g = price_and_greeks(100, 100, 1, 0.05, 0.20, True)
    assert abs(g.price - 10.4506) < 0.01
    assert abs(g.delta - 0.6368) < 0.01


def test_put_call_parity_holds():
    import math

    spot, strike, t, r, vol = 100, 95, 0.5, 0.03, 0.25
    call = price_and_greeks(spot, strike, t, r, vol, True)
    put = price_and_greeks(spot, strike, t, r, vol, False)
    # C - P = S - K*e^(-rT)
    lhs = call.price - put.price
    rhs = spot - strike * math.exp(-r * t)
    assert abs(lhs - rhs) < 0.01


def test_degenerate_inputs_return_zeros():
    g = price_and_greeks(0, 100, 1, 0.05, 0.2, True)
    assert g.price == 0.0
    g2 = price_and_greeks(100, 100, 0, 0.05, 0.2, True)
    assert g2.price == 0.0


def test_implied_volatility_recovers_input_vol():
    true_vol = 0.35
    market_price = price_and_greeks(100, 110, 0.5, 0.05, true_vol, False).price
    iv = implied_volatility(market_price, 100, 110, 0.5, 0.05, False)
    assert iv is not None
    assert abs(iv - true_vol) < 0.01


def test_implied_volatility_returns_none_outside_bounds():
    # A price far above any plausible vol bound should fail to converge
    iv = implied_volatility(10_000, 100, 100, 0.1, 0.05, True)
    assert iv is None
