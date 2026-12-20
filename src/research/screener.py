"""Training-only candidate screening for cointegrated pairs."""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from src.research.data import align_pair, candidate_pairs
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

    def to_dict(self) -> dict:
        return asdict(self)


def screen(
    symbols: list[str] | None = None,
    *,
    train_end: str | None = None,
    min_observations: int = 504,
    min_correlation: float = 0.65,
    max_half_life: float = 126,
) -> list[PairCandidate]:
    found: list[PairCandidate] = []
    for symbol_y, symbol_x in candidate_pairs(symbols):
        try:
            pair = align_pair(symbol_y, symbol_x, min_observations=min_observations)
        except (ValueError, OSError):
            continue
        frame = pair.frame.loc[:train_end] if train_end else pair.frame
        if len(frame) < min_observations:
            continue
        correlation = float(np.corrcoef(frame["log_y"], frame["log_x"])[0, 1])
        if not np.isfinite(correlation) or correlation < min_correlation:
            continue
        result, _ = engle_granger(frame["log_y"].to_numpy(), frame["log_x"].to_numpy())
        if result.stationary_5pct and 1 <= result.half_life <= max_half_life and result.beta > 0:
            found.append(PairCandidate(
                symbol_y, symbol_x, correlation, pair.coverage, result.alpha, result.beta,
                result.adf_stat, result.half_life, result.observations,
            ))
    return sorted(found, key=lambda item: (item.adf_stat, -item.correlation))
