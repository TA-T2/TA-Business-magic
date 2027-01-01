from __future__ import annotations

import json
import math
import asyncio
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
    beta_method: Literal["ols", "tls", "returns_beta", "median"] = "ols"
    horizon_mode: Literal["preset", "custom", "max_available"] = "preset"
    custom_horizons: list[int] = Field(default_factory=list, max_length=8)
    algorithm: Literal["static_mean_reversion", "rolling_beta", "bollinger", "momentum"] = "static_mean_reversion"
    horizons: list[int] = Field(default_factory=lambda: [90, 180, 365], min_length=1, max_length=8)
    lookback: int = Field(default=60, ge=20, le=756)
    entry_z: float = Field(default=2.0, ge=0.5, le=5.0)
    exit_z: float = Field(default=0.5, ge=0.05, le=2.0)
    stop_z: float = Field(default=4.0, ge=1.0, le=8.0)
    max_holding_days: int = Field(default=60, ge=1, le=756)
    borrow_rate: float = Field(default=0.10, ge=0, le=2)
    commission_bps: float = Field(default=10.0, ge=0, le=500)
    slippage_bps: float = Field(default=15.0, ge=0, le=500)


class OptionsPairsRequest(BaseModel):
    underlying: str = Field(min_length=1, max_length=80)
    expiry_date: int = Field(gt=0)
    call_codes: list[str] = Field(min_length=1, max_length=20)
    put_codes: list[str] = Field(min_length=1, max_length=20)
    estimation_days: Literal[120, 60, 20] = 120
    signal_days: Literal[30, 20] = 30
    strategy: Literal["single", "staged"] = "single"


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


def _safe_corr(frame, left: str, right: str) -> float | None:
    value = frame[left].corr(frame[right])
    return float(value) if value == value and math.isfinite(float(value)) else None


def _window_summary(frame, request, *, include_points: bool = False):
    """Run one isolated window for honest multi-horizon comparisons."""
    from dataclasses import asdict
    from src.research.backtest import BacktestConfig, run
    from src.research.metrics import calculate
    from src.research.statistics import engle_granger

    coint, _ = engle_granger(
        frame.log_y.to_numpy(), frame.log_x.to_numpy(),
        beta_override=request.manual_beta if request.beta_mode == "manual" else None,
        beta_method=request.beta_method,
    )
    config = BacktestConfig(
        lookback=request.lookback, entry_z=request.entry_z, exit_z=request.exit_z,
        stop_z=request.stop_z, max_holding_days=request.max_holding_days,
        commission_bps=request.commission_bps, slippage_bps=request.slippage_bps,
        annual_borrow_rate=request.borrow_rate,
        dynamic_beta=request.algorithm == "rolling_beta",
        strategy="momentum" if request.algorithm == "momentum" else "mean_reversion",
    )
    result = run(frame, coint.alpha, coint.beta, config)
    payload = {
        "start_date": str(frame.index.min().date()), "end_date": str(frame.index.max().date()),
        "observations": int(len(frame)), "alpha": coint.alpha, "beta": coint.beta,
        "adf_stat": coint.adf_stat, "p_value": coint.p_value,
        "p_value_display": _p_value_label(coint.p_value),
        "stationary_5pct": coint.stationary_5pct, "half_life": coint.half_life,
        "metrics": calculate(result).to_dict(),
        "correlation": _safe_corr(frame.log_y.diff().to_frame("y").join(frame.log_x.diff().to_frame("x")).dropna(), "y", "x"),
    }
    if include_points:
        first_y, first_x = float(frame.price_y.iloc[0]), float(frame.price_x.iloc[0])
        payload["config"] = asdict(config)
        payload["trades"] = [asdict(trade) for trade in result.trades]
        payload["points"] = [{
            "date": str(timestamp.date()), "y": float(frame.loc[timestamp].price_y / first_y * 100),
            "x": float(frame.loc[timestamp].price_x / first_x * 100), "spread": float(row.spread),
            "zscore": None if not math.isfinite(float(row.zscore)) else float(row.zscore),
            "position": int(row.position), "gross_equity": float(row.gross_equity / config.initial_capital),
            "net_equity": float(row.equity / config.initial_capital), "beta": float(row.beta),
        } for timestamp, row in result.equity.iterrows()]
    return payload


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


@router.get("/options/universe")
async def options_pairs_universe():
    """Return same-underlying/same-expiry Call-Put groups for the bonus lab."""
    from src.discovery.registry import InstrumentRegistry
    from src.storage import option_daily_store

    registry = InstrumentRegistry()
    await registry.initialize()
    groups: dict[tuple[str, int], dict] = {}
    for instrument in await registry.list_all():
        if instrument.contract_type not in {"call", "put"} or not instrument.underlying or not instrument.expiry_date:
            continue
        key = (instrument.underlying, instrument.expiry_date)
        group = groups.setdefault(key, {"underlying": instrument.underlying, "expiry_date": instrument.expiry_date, "calls": [], "puts": []})
        row = {
            "ins_code": instrument.ins_code, "symbol": instrument.name, "strike": instrument.strike,
            "has_daily_file": option_daily_store.inspect(instrument.ins_code).audited,
        }
        group["calls" if instrument.contract_type == "call" else "puts"].append(row)
    result = [group for group in groups.values() if group["calls"] and group["puts"]]
    result.sort(key=lambda item: (item["underlying"], item["expiry_date"]))
    return {"groups": result, "count": len(result)}


@router.post("/options/analyze")
async def analyze_options_pairs(request: OptionsPairsRequest):
    """Analyze every selected Call x Put combination under the PDF rules."""
    from src.discovery.registry import InstrumentRegistry

    if len(request.call_codes) * len(request.put_codes) > 400:
        raise HTTPException(422, "تعداد زوج‌ها بیش از ۴۰۰ است؛ قراردادها را محدودتر انتخاب کن")
    registry = InstrumentRegistry()
    await registry.initialize()
    instruments = {item.ins_code: item for item in await registry.list_all()}
    calls = [instruments.get(code) for code in request.call_codes]
    puts = [instruments.get(code) for code in request.put_codes]
    if any(item is None for item in calls + puts):
        raise HTTPException(422, "یکی از قراردادهای انتخاب‌شده در رجیستری پیدا نشد")
    if any(item.contract_type != "call" for item in calls) or any(item.contract_type != "put" for item in puts):
        raise HTTPException(422, "فقط ترکیب Call با Put مجاز است")
    if any(item.underlying != request.underlying or item.expiry_date != request.expiry_date for item in calls + puts):
        raise HTTPException(422, "دارایی پایه و سررسید همه‌ی قراردادها باید یکسان باشد")
    try:
        from src.research.options_pairs import analyze_selection
        result = await asyncio.to_thread(
            analyze_selection, request.call_codes, request.put_codes, request.expiry_date,
            request.estimation_days, request.signal_days, request.strategy,
        )
        result["underlying"] = request.underlying
        return _json_safe(result)
    except (ValueError, OSError, KeyError, IndexError) as exc:
        raise HTTPException(422, f"تحلیل زوج‌های اختیار در دسترس نیست: {exc}") from exc


@router.post("/analyze")
async def analyze_pair(request: PairAnalysisRequest):
    """Run a user-configured exploratory pair analysis without saving a study."""
    if request.symbol_y == request.symbol_x:
        raise HTTPException(422, "دو نماد باید متفاوت باشند")
    if request.exit_z >= request.entry_z or request.entry_z >= request.stop_z:
        raise HTTPException(422, "thresholds must satisfy exit_z < entry_z < stop_z")
    if request.beta_mode == "manual" and request.manual_beta is None:
        raise HTTPException(422, "manual_beta is required when beta_mode is manual")
    requested_for_validation = request.custom_horizons if request.horizon_mode == "custom" else request.horizons
    if request.horizon_mode == "custom" and not request.custom_horizons:
        raise HTTPException(422, "در حالت دستی حداقل یک افق وارد کن")
    if any(h < request.lookback + 5 for h in requested_for_validation):
        raise HTTPException(422, "هر افق باید حداقل به اندازه‌ی lookback به‌علاوه‌ی ۵ روز باشد")
    try:
        import pandas as pd
        from src.research.data import align_pair, load_adjusted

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

        summary = _window_summary(selected, request, include_points=True)
        full_y = load_adjusted(request.symbol_y)
        full_x = load_adjusted(request.symbol_x)
        returns = selected[["log_y", "log_x"]].diff().dropna()
        rolling_beta = selected.log_y.rolling(request.lookback).cov(selected.log_x) / selected.log_x.rolling(request.lookback).var()
        rolling_corr = returns.log_y.rolling(request.lookback).corr(returns.log_x)
        beta_tail = rolling_beta.dropna().iloc[-1] if not rolling_beta.dropna().empty else None
        corr_tail = rolling_corr.dropna().iloc[-1] if not rolling_corr.dropna().empty else None
        spread_series = selected.log_y - summary["alpha"] - summary["beta"] * selected.log_x
        def slope(values):
            values = values.dropna()
            return float(__import__("numpy").polyfit(range(len(values)), values.to_numpy(), 1)[0]) if len(values) > 1 else None
        trend_full = slope(spread_series)
        trend_recent = slope(spread_series.tail(60))
        beta_by_date = rolling_beta.to_dict()
        corr_by_date = rolling_corr.to_dict()
        for point in summary["points"]:
            stamp = pd.Timestamp(point["date"])
            point["rolling_beta"] = beta_by_date.get(stamp)
            point["rolling_corr"] = corr_by_date.get(stamp)
        if request.horizon_mode == "custom":
            requested_horizons = request.custom_horizons
        elif request.horizon_mode == "max_available":
            requested_horizons = [len(selected)]
        else:
            requested_horizons = request.horizons
        horizon_results = []
        for horizon in sorted(set(requested_horizons)):
            window = selected.tail(horizon)
            if len(window) < minimum:
                horizon_results.append({
                    "days": horizon, "start_date": str(window.index.min().date()),
                    "end_date": str(window.index.max().date()), "observations": int(len(window)),
                    "sufficient": False,
                })
            else:
                horizon_results.append({"days": horizon, "sufficient": True, **_window_summary(window, request)})
        quality = {
            "y_observations": int(len(full_y)), "x_observations": int(len(full_x)),
            "overlap_observations": int(len(selected)), "coverage": float(pair.coverage),
            "sufficient_for_analysis": True, "minimum_required": minimum,
            "recent_60_observations": int(len(selected.tail(60))),
            "recent_180_observations": int(len(selected.tail(180))),
        }
        relationship = {
            "return_correlation": float(returns.log_y.corr(returns.log_x)),
            "recent_return_correlation": float(corr_tail) if corr_tail is not None and math.isfinite(float(corr_tail)) else None,
            "full_beta": summary["beta"],
            "recent_beta": float(beta_tail) if beta_tail is not None and math.isfinite(float(beta_tail)) else None,
            "beta_change_pct": (float(beta_tail) / summary["beta"] - 1) if beta_tail is not None and summary["beta"] else None,
            "current_zscore": summary["points"][-1]["zscore"],
            "spread_trend_full": trend_full, "spread_trend_recent": trend_recent,
            "recent_volatility": float(spread_series.tail(60).std()),
            "full_volatility": float(spread_series.std()),
            "stability": "پایدار" if corr_tail is not None and float(corr_tail) >= 0.5 and beta_tail is not None and abs(float(beta_tail) / summary["beta"] - 1) <= 0.25 else "نیازمند بررسی",
        }
        payload = {
            "symbols": [request.symbol_y, request.symbol_x],
            "analysis_start": str(selected.index.min().date()),
            "analysis_end": str(selected.index.max().date()),
            "availability": {
                "start_date": str(available_start), "end_date": str(available_end),
                "observations": int(len(pair.frame)), "overlap_observations": int(len(selected)),
                "coverage": float(pair.coverage),
            },
            "beta_mode": request.beta_mode, "beta_method": request.beta_method,
            "horizon_mode": request.horizon_mode, "algorithm": request.algorithm,
            "alpha": summary["alpha"], "beta": summary["beta"], "adf_stat": summary["adf_stat"],
            "p_value": summary["p_value"], "p_value_display": summary["p_value_display"],
            "p_value_underflow": summary["p_value"] == 0,
            "critical_1pct": None, "critical_5pct": None, "critical_10pct": None,
            "stationary_5pct": summary["stationary_5pct"], "half_life": summary["half_life"],
            "observations": int(len(selected)), "test_method": "Engle-Granger / CADF",
            "borrow_rate": request.borrow_rate, "config": summary["config"],
            "metrics": summary["metrics"], "trades": summary["trades"], "points": summary["points"],
            "quality": quality, "relationship": relationship, "horizons": horizon_results,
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
