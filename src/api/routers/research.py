from __future__ import annotations

import json
import math
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.utils.settings import settings

router = APIRouter(prefix="/research", tags=["research"])


class PairAnalysisRequest(BaseModel):
    symbol_y: str = Field(min_length=1, max_length=80)
    symbol_x: str = Field(min_length=1, max_length=80)
    start_date: str | None = None
    end_date: str | None = None
    beta_mode: Literal["auto", "manual"] = "auto"
    manual_beta: float | None = Field(default=None, gt=0, le=20)
    algorithm: Literal["static_mean_reversion", "rolling_beta"] = "static_mean_reversion"
    lookback: int = Field(default=60, ge=20, le=756)
    entry_z: float = Field(default=2.0, ge=0.5, le=5.0)
    exit_z: float = Field(default=0.5, ge=0.05, le=2.0)
    stop_z: float = Field(default=4.0, ge=1.0, le=8.0)
    max_holding_days: int = Field(default=60, ge=1, le=756)
    borrow_rate: float = Field(default=0.10, ge=0, le=2)
    commission_bps: float = Field(default=10.0, ge=0, le=500)
    slippage_bps: float = Field(default=15.0, ge=0, le=500)


def _p_value_label(value: float | None) -> str | None:
    if value is None:
        return None
    if value == 0:
        # statsmodels uses floating-point underflow for very small MacKinnon
        # probabilities; zero is not an exact mathematical probability.
        return "<1e-12"
    return f"{value:.4g}"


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


@router.get("/universe")
async def research_universe(min_observations: int = 30):
    """Return every underlying with enough daily data for user-selected studies."""
    if min_observations < 30 or min_observations > 5000:
        raise HTTPException(400, "min_observations must be between 30 and 5000")
    try:
        from src.research.data import load_adjusted
        from src.storage import underlying_store

        symbols = []
        for path in sorted(underlying_store.underlying_dir().glob("*.parquet")):
            symbol = path.stem
            try:
                frame = load_adjusted(symbol)
            except Exception:
                continue
            if len(frame) < min_observations:
                continue
            symbols.append({
                "symbol": symbol,
                "start_date": str(frame.index.min().date()),
                "end_date": str(frame.index.max().date()),
                "observations": int(len(frame)),
            })
        return {"symbols": symbols, "count": len(symbols), "min_observations": min_observations}
    except OSError as exc:
        raise HTTPException(503, f"research universe unavailable: {exc}") from exc


@router.post("/analyze")
async def analyze_pair(request: PairAnalysisRequest):
    """Run a user-configured exploratory pair analysis without saving a study."""
    if request.symbol_y == request.symbol_x:
        raise HTTPException(422, "دو نماد باید متفاوت باشند")
    if request.exit_z >= request.entry_z or request.entry_z >= request.stop_z:
        raise HTTPException(422, "thresholds must satisfy exit_z < entry_z < stop_z")
    if request.beta_mode == "manual" and request.manual_beta is None:
        raise HTTPException(422, "manual_beta is required when beta_mode is manual")
    try:
        import pandas as pd
        from dataclasses import asdict
        from src.research.backtest import BacktestConfig, run
        from src.research.data import align_pair
        from src.research.metrics import calculate
        from src.research.statistics import engle_granger

        pair = align_pair(request.symbol_y, request.symbol_x, min_observations=30)
        available_start = pair.frame.index.min().date()
        available_end = pair.frame.index.max().date()
        start = pd.Timestamp(request.start_date) if request.start_date else pd.Timestamp(available_start)
        end = pd.Timestamp(request.end_date) if request.end_date else pd.Timestamp(available_end)
        if start > end:
            raise HTTPException(422, "start_date must be before end_date")
        selected = pair.frame.loc[(pair.frame.index >= start) & (pair.frame.index <= end)]
        minimum = max(30, request.lookback + 5)
        if len(selected) < minimum:
            raise HTTPException(422, f"بازه‌ی انتخاب‌شده فقط {len(selected)} روز مشترک دارد؛ حداقل {minimum} روز لازم است")

        coint, _ = engle_granger(
            selected.log_y.to_numpy(), selected.log_x.to_numpy(),
            beta_override=request.manual_beta if request.beta_mode == "manual" else None,
        )
        config = BacktestConfig(
            lookback=request.lookback,
            entry_z=request.entry_z,
            exit_z=request.exit_z,
            stop_z=request.stop_z,
            max_holding_days=request.max_holding_days,
            commission_bps=request.commission_bps,
            slippage_bps=request.slippage_bps,
            annual_borrow_rate=request.borrow_rate,
            dynamic_beta=request.algorithm == "rolling_beta",
        )
        result = run(selected, coint.alpha, coint.beta, config)
        metrics = calculate(result)
        first_y = float(selected.price_y.iloc[0])
        first_x = float(selected.price_x.iloc[0])
        points = []
        for timestamp, row in result.equity.iterrows():
            source = selected.loc[timestamp]
            points.append({
                "date": str(timestamp.date()),
                "y": float(source.price_y / first_y * 100),
                "x": float(source.price_x / first_x * 100),
                "spread": float(row.spread),
                "zscore": None if not math.isfinite(float(row.zscore)) else float(row.zscore),
                "position": int(row.position),
                "gross_equity": float(row.gross_equity / config.initial_capital),
                "net_equity": float(row.equity / config.initial_capital),
                "beta": float(row.beta),
            })
        payload = {
            "symbols": [request.symbol_y, request.symbol_x],
            "analysis_start": str(selected.index.min().date()),
            "analysis_end": str(selected.index.max().date()),
            "availability": {
                "start_date": str(available_start), "end_date": str(available_end),
                "observations": int(len(pair.frame)), "overlap_observations": int(len(selected)),
                "coverage": float(pair.coverage),
            },
            "beta_mode": request.beta_mode,
            "algorithm": request.algorithm,
            "alpha": coint.alpha, "beta": coint.beta, "adf_stat": coint.adf_stat,
            "p_value": coint.p_value, "p_value_display": _p_value_label(coint.p_value),
            "p_value_underflow": coint.p_value == 0,
            "critical_1pct": coint.critical_1pct, "critical_5pct": coint.critical_5pct,
            "critical_10pct": coint.critical_10pct, "stationary_5pct": coint.stationary_5pct,
            "half_life": coint.half_life, "observations": coint.observations,
            "test_method": coint.test_method, "borrow_rate": config.annual_borrow_rate,
            "config": asdict(config), "metrics": metrics.to_dict(),
            "trades": [asdict(trade) for trade in result.trades], "points": points,
        }
        return _json_safe(payload)
    except HTTPException:
        raise
    except (ValueError, OSError, KeyError, IndexError) as exc:
        raise HTTPException(422, f"pair analysis unavailable: {exc}") from exc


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
