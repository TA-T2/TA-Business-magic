from src.pricing.binomial import binomial_price, strategy_rankings


def test_binomial_converges_near_black_scholes():
    price = binomial_price(100, 100, 1, 0.05, 0.2, True, steps=400)
    assert abs(price - 10.45) < 0.1


def test_strategy_rankings_are_bounded_and_ordered():
    rows = strategy_rankings(is_call=True, spot=100, strike=105, days=60, iv=0.35)
    assert len(rows) == 3
    assert all(0 <= row["score"] <= 100 for row in rows)
    assert rows[0]["score"] >= rows[-1]["score"]
