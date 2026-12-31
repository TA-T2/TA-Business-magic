from __future__ import annotations

import json
import math

from fastapi import APIRouter, HTTPException

from src.utils.settings import settings

router = APIRouter(prefix="/research", tags=["research"])


def _runs():
    settings.research_dir.mkdir(parents=True, exist_ok=True)
    return sorted((p for p in settings.research_dir.iterdir() if (p / "result.json").is_file()), reverse=True)


def _studies():
    settings.research_dir.mkdir(parents=True, exist_ok=True)
    return sorted((p for p in settings.research_dir.iterdir() if (p / "study.json").is_file()), reverse=True)


def _json_safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value


def _read_json(path):
    return _json_safe(json.loads(path.read_text(encoding="utf-8")))


@router.get("/runs")
async def list_runs():
    return [_read_json(path / "result.json") for path in _runs()]


@router.get("/runs/{run_id}")
async def get_run(run_id: str):
    if "/" in run_id or ".." in run_id:
        raise HTTPException(400, "invalid run id")
    result = settings.research_dir / run_id / "result.json"
    if not result.is_file():
        raise HTTPException(404, "research run not found")
    return _read_json(result)


@router.get("/studies")
async def list_studies():
    """Return complete batch studies for the presentation dashboard."""
    return [_read_json(path / "study.json") for path in _studies()]


@router.get("/studies/latest")
async def latest_study():
    studies = _studies()
    if not studies:
        raise HTTPException(404, "research study not found")
    return _read_json(studies[0] / "study.json")


@router.get("/studies/{study_id}/pair")
async def study_pair(study_id: str, symbol_y: str, symbol_x: str):
    """Return an explainable test-period chart for one studied pair."""
    if "/" in study_id or ".." in study_id:
        raise HTTPException(400, "invalid study id")
    study_path = settings.research_dir / study_id / "study.json"
    if not study_path.is_file():
        raise HTTPException(404, "research study not found")
    study = json.loads(study_path.read_text(encoding="utf-8"))
    try:
        from dataclasses import asdict
        import pandas as pd
        from src.research.backtest import BacktestConfig, run
        from src.research.data import align_pair
        from src.research.statistics import engle_granger

        pair = align_pair(symbol_y, symbol_x, min_observations=252)
        split = study["split_date"]
        train = pair.frame.loc[:split]
        test = pair.frame.loc[split:].iloc[1:]
        coint, _ = engle_granger(train.log_y.to_numpy(), train.log_x.to_numpy())
        config = BacktestConfig(dynamic_beta=True, annual_borrow_rate=0.10)
        work = pd.concat([train.tail(config.lookback + 2), test])
        work = work.loc[~work.index.duplicated(keep="last")]
        result = run(work, coint.alpha, coint.beta, config)
        equity = result.equity.loc[result.equity.index >= test.index[0]]
        first_y = float(test.price_y.iloc[0])
        first_x = float(test.price_x.iloc[0])
        points = []
        for date, row in equity.iterrows():
            points.append({
                "date": str(date.date()),
                "y": float(test.loc[date, "price_y"] / first_y * 100) if date in test.index else None,
                "x": float(test.loc[date, "price_x"] / first_x * 100) if date in test.index else None,
                "spread": float(row["spread"]),
                "zscore": None if not math.isfinite(float(row["zscore"])) else float(row["zscore"]),
                "position": int(row["position"]),
                "gross_equity": float(row["gross_equity"] / config.initial_capital),
                "net_equity": float(row["equity"] / config.initial_capital),
                "beta": float(row["beta"]),
            })
        return _json_safe({
            "symbols": [symbol_y, symbol_x], "split_date": split,
            "alpha": coint.alpha, "beta": coint.beta, "adf_stat": coint.adf_stat,
            "p_value": coint.p_value, "half_life": coint.half_life,
            "observations": coint.observations, "test_method": coint.test_method,
            "borrow_rate": config.annual_borrow_rate,
            "trades": [asdict(trade) for trade in result.trades], "points": points,
        })
    except (ValueError, OSError, KeyError, IndexError) as exc:
        raise HTTPException(422, f"pair chart unavailable: {exc}") from exc
