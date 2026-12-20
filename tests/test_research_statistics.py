import numpy as np

from src.research.statistics import engle_granger


def test_cointegrated_random_walk_is_detected():
    rng = np.random.default_rng(42)
    x = np.cumsum(rng.normal(0, 0.02, 1200))
    noise = np.zeros(1200)
    for i in range(1, len(noise)):
        noise[i] = 0.75 * noise[i - 1] + rng.normal(0, 0.01)
    y = 0.4 + 1.7 * x + noise
    result, spread = engle_granger(y, x)
    assert result.stationary_5pct
    assert abs(result.beta - 1.7) < 0.05
    assert 1 < result.half_life < 10
    assert abs(spread.mean()) < 1e-8


def test_independent_random_walks_are_not_detected():
    rng = np.random.default_rng(7)
    x = np.cumsum(rng.normal(size=800))
    y = np.cumsum(rng.normal(size=800))
    result, _ = engle_granger(y, x)
    assert not result.stationary_5pct
