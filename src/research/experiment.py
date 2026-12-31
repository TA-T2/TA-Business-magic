"""Reproducible train/test experiment orchestration."""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from src.research.backtest import BacktestConfig, run
from src.research.data import align_pair
from src.research.metrics import calculate, scenario_metrics, validation_verdict
from src.research.statistics import engle_granger
from src.research.validation import sensitivity, walk_forward
from src.utils.settings import settings


def run_experiment(symbol_y: str, symbol_x: str, split_date: str, config: BacktestConfig | None = None, *, label: str | None = None) -> Path:
    cfg = config or BacktestConfig()
    pair = align_pair(symbol_y, symbol_x, min_observations=max(cfg.lookback * 3, 252))
    train = pair.frame.loc[:split_date]
    test = pair.frame.loc[split_date:].iloc[1:]
    if len(train) < 252 or len(test) < cfg.lookback + 30:
        raise ValueError("train and test periods are too short")
    coint, _ = engle_granger(train.log_y.to_numpy(), train.log_x.to_numpy())
    if not coint.stationary_5pct:
        raise ValueError("pair is not cointegrated in the training period")
    backtest = run(test, coint.alpha, coint.beta, cfg)
    metrics = calculate(backtest)
    scenarios = {name: value.to_dict() for name, value in scenario_metrics(backtest).items()}
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run_id = f"{label or f'{symbol_y}-{symbol_x}'}-{stamp}"
    output = settings.research_dir / run_id
    output.mkdir(parents=True, exist_ok=False)
    backtest.equity.reset_index().to_csv(output / "equity.csv", index=False)
    backtest.trades_frame().to_csv(output / "trades.csv", index=False)
    folds = walk_forward(pair.frame, cfg)
    payload = {
        "run_id": run_id, "symbols": [symbol_y, symbol_x], "split_date": split_date,
        "train": [str(train.index[0].date()), str(train.index[-1].date())],
        "test": [str(test.index[0].date()), str(test.index[-1].date())],
        "coverage": pair.coverage, "cointegration": asdict(coint), "config": asdict(cfg),
        "metrics": metrics.to_dict(),
        "scenarios": scenarios,
        "walk_forward": [asdict(item) for item in folds],
        "sensitivity": sensitivity(test, coint.alpha, coint.beta, cfg),
        "verdict": validation_verdict(metrics, [item.total_return for item in folds]),
    }
    (output / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return output
