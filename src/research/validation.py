"""Walk-forward and parameter-plateau validation."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace

import pandas as pd

from src.research.backtest import BacktestConfig, run
from src.research.metrics import calculate
from src.research.statistics import engle_granger


@dataclass(frozen=True)
class FoldResult:
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    adf_stat: float
    beta: float
    total_return: float
    max_drawdown: float
    trades: int


def walk_forward(frame: pd.DataFrame, config: BacktestConfig, train_days: int = 756, test_days: int = 252) -> list[FoldResult]:
    folds: list[FoldResult] = []
    cursor = train_days
    while cursor + test_days <= len(frame):
        train = frame.iloc[cursor - train_days:cursor]
        test = frame.iloc[cursor:cursor + test_days]
        coint, _ = engle_granger(train.log_y.to_numpy(), train.log_x.to_numpy())
        if coint.stationary_5pct:
            result = run(test, coint.alpha, coint.beta, config)
            metrics = calculate(result)
            folds.append(FoldResult(
                str(train.index[0].date()), str(train.index[-1].date()),
                str(test.index[0].date()), str(test.index[-1].date()),
                coint.adf_stat, coint.beta, metrics.total_return, metrics.max_drawdown, metrics.trade_count,
            ))
        cursor += test_days
    return folds


def sensitivity(frame: pd.DataFrame, alpha: float, beta: float, base: BacktestConfig) -> list[dict]:
    rows: list[dict] = []
    for lookback in sorted({max(20, base.lookback // 2), base.lookback, base.lookback * 2}):
        for entry in (base.entry_z - 0.5, base.entry_z, base.entry_z + 0.5):
            cfg = replace(base, lookback=lookback, entry_z=entry)
            metrics = calculate(run(frame, alpha, beta, cfg))
            rows.append({"lookback": lookback, "entry_z": entry, **metrics.to_dict()})
    return rows
