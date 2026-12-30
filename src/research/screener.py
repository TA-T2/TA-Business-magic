"""Training-only candidate screening for cointegrated pairs."""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from src.research.data import align_pair, available_symbols, candidate_pairs, load_adjusted
from src.research.statistics import engle_granger


@dataclass(frozen=True)
class PairCandidate:
    symbol_y: str
    symbol_x: str
    correlation: float
    coverage: float
    alpha: float
    beta: float
    adf_stat: float
    half_life: float
    observations: int
    recent_correlation: float = float("nan")
    correlation_stable: bool = False
    coint_p_value: float | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def screen(
    symbols: list[str] | None = None,
    *,
    train_end: str | None = None,
    min_observations: int = 504,
    min_correlation: float = 0.65,
    max_half_life: float = 126,
    recent_window: int = 126,
    min_recent_correlation: float = 0.50,
) -> list[PairCandidate]:
    found: list[PairCandidate] = []
    universe = symbols or available_symbols(min_observations)
    loaded = {symbol: load_adjusted(symbol) for symbol in universe}
    for symbol_y, symbol_x in candidate_pairs(universe):
        try:
            pair = align_pair(symbol_y, symbol_x, min_observations=min_observations, series=loaded)
        except (ValueError, OSError):
            continue
        frame = pair.frame.loc[:train_end] if train_end else pair.frame
        if len(frame) < min_observations:
            continue
        correlation = float(np.corrcoef(frame["log_y"], frame["log_x"])[0, 1])
        if not np.isfinite(correlation) or correlation < min_correlation:
            continue
        recent = frame.tail(min(recent_window, len(frame)))
        recent_correlation = float(np.corrcoef(recent["log_y"], recent["log_x"])[0, 1])
        correlation_stable = bool(
            np.isfinite(recent_correlation)
            and recent_correlation >= min_recent_correlation
            and recent_correlation >= correlation - 0.15
        )
        if not correlation_stable:
            continue
        result, _ = engle_granger(frame["log_y"].to_numpy(), frame["log_x"].to_numpy())
        if result.stationary_5pct and 1 <= result.half_life <= max_half_life and result.beta > 0:
            found.append(PairCandidate(
                symbol_y, symbol_x, correlation, pair.coverage, result.alpha, result.beta,
                result.adf_stat, result.half_life, result.observations,
                recent_correlation, correlation_stable, result.p_value,
            ))
    return sorted(found, key=lambda item: (item.adf_stat, -item.correlation))
