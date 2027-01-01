"""Call-Put cointegration research required by the options-pairs bonus.

The module intentionally uses the option contracts' own daily closing prices,
keeps the regression fixed during the signal window, and never fills missing
or non-traded prices with synthetic values.
"""
from __future__ import annotations

from itertools import product
import math

import numpy as np
import pandas as pd

from src.storage import option_daily_store


def option_series(ins_code: str, expiry_date: int) -> pd.Series:
    rows = option_daily_store.candles(ins_code, "1D")
    records: list[tuple[pd.Timestamp, float]] = []
    expiry = pd.to_datetime(str(expiry_date), format="%Y%m%d", errors="coerce")
    for row in rows:
        date = pd.to_datetime(row.get("ts"), errors="coerce")
        price = float(row.get("close") or 0)
        if pd.isna(date) or price <= 0:
            continue
        # The parquet/JSON store may return UTC timestamps while the expiry
        # comes from the Jalali-derived registry as a timezone-naive date.
        # Compare normalized naive dates so valid rows are not rejected with
        # a tz-aware/tz-naive TypeError.
        if getattr(date, "tzinfo", None) is not None:
            date = date.tz_localize(None)
        if not pd.isna(expiry) and date.normalize() > expiry.normalize():
            continue
        records.append((date.normalize(), price))
    if not records:
        return pd.Series(dtype=float, name=ins_code)
    return pd.Series(dict(records), dtype=float, name=ins_code).sort_index()


def _adf_pvalue(series: np.ndarray) -> float | None:
    # The short 20+20 window is explicitly supported by the brief.  ADF can
    # still be estimated on a 20-observation training sample; reject only
    # truly unusable tiny samples rather than silently disabling the test.
    if len(series) < 8:
        return None
    try:
        from statsmodels.tsa.stattools import adfuller
        return float(adfuller(series, regression="c", autolag="AIC")[1])
    except (ImportError, ValueError, TypeError):
        return None


def _cadf(call_log: np.ndarray, put_log: np.ndarray, alpha: float, beta: float, spread: np.ndarray) -> dict:
    try:
        from statsmodels.tsa.stattools import coint
        statistic, p_value, critical = coint(call_log, put_log, trend="c", autolag="aic")
        return {
            "adf_stat": float(statistic), "p_value": float(p_value),
            "critical_1pct": float(critical[0]), "critical_5pct": float(critical[1]),
            "critical_10pct": float(critical[2]),
            "test_method": "statsmodels Engle-Granger CADF / MacKinnon",
        }
    except (ImportError, ValueError, TypeError):
        return {
            "adf_stat": None, "p_value": None, "critical_1pct": None,
            "critical_5pct": None, "critical_10pct": None,
            "test_method": "CADF unavailable: statsmodels is not installed",
        }


def _format_p(value: float | None) -> str | None:
    if value is None:
        return None
    return "<1e-12" if value == 0 else f"{value:.5g}"


def _trade_summary(trades: list[dict]) -> dict:
    closed = [trade for trade in trades if trade["exit_date"]]
    returns = np.array([float(trade["net_return"]) for trade in closed], dtype=float)
    return {
        "cycles": len(closed),
        "open_cycles": len(trades) - len(closed),
        "average_holding_days": float(np.mean([trade["holding_days"] for trade in closed])) if closed else 0.0,
        "average_budget_used": float(np.mean([trade["max_budget_used"] for trade in trades])) if trades else 0.0,
        "total_return": float(returns.sum()) if len(returns) else 0.0,
        "win_rate": float((returns > 0).mean()) if len(returns) else 0.0,
    }


def _run_strategy(signal_frame: pd.DataFrame, beta: float, strategy: str) -> dict:
    """Run the two prescribed strategies on the exact same signal window."""
    direction = 0
    stage = 0
    budget_used = 0.0
    entry_date = ""
    entry_equity = 1.0
    entry_budget = 0.0
    trades: list[dict] = []
    equity = 1.0
    rows: list[dict] = []
    for index, (date, row) in enumerate(signal_frame.iterrows()):
        z = float(row["zscore"]) if math.isfinite(float(row["zscore"])) else math.nan
        previous_z = float(signal_frame.iloc[index - 1]["zscore"]) if index else 0.0
        signal = ""
        allocation = 0.0
        prior_equity = equity
        if direction:
            should_exit = (direction < 0 and z <= 0) or (direction > 0 and z >= 0)
            if should_exit:
                signal = "exit"
                holding = index - int(signal_frame.index.get_loc(pd.Timestamp(entry_date))) if entry_date else 0
                trades.append({
                    "entry_date": entry_date, "exit_date": str(date.date()), "side": direction,
                    "stages": stage, "holding_days": holding, "net_return": equity / entry_equity - 1,
                    "max_budget_used": budget_used, "reason": "mean_reversion",
                })
                direction, stage, budget_used, entry_date = 0, 0, 0.0, ""
            elif strategy == "staged" and stage < 3:
                level = stage + 1
                reached = (direction < 0 and z >= level) or (direction > 0 and z <= -level)
                if reached:
                    allocation = (1.0 - budget_used) / 3.0
                    budget_used += allocation
                    stage += 1
                    signal = f"scale_{stage}"
        if not direction and math.isfinite(z):
            crossed_short = previous_z < 1 <= z
            crossed_long = previous_z > -1 >= z
            if crossed_short or crossed_long:
                direction = -1 if crossed_short else 1
                stage = 1
                allocation = 1.0 if strategy == "single" else 1.0 / 3.0
                budget_used = allocation
                entry_date = str(date.date())
                entry_equity = equity
                entry_budget = budget_used
                signal = "entry_short" if direction < 0 else "entry_long"
        daily_spread_return = float(row["call_return"] - beta * row["put_return"])
        equity *= 1.0 + (direction * budget_used * daily_spread_return)
        rows.append({
            "date": str(date.date()), "zscore": z, "spread": float(row["spread"]),
            "mean": float(row["mean"]), "std": float(row["std"]),
            "upper_1": float(row["mean"] + row["std"]), "lower_1": float(row["mean"] - row["std"]),
            "upper_2": float(row["mean"] + 2 * row["std"]), "lower_2": float(row["mean"] - 2 * row["std"]),
            "upper_3": float(row["mean"] + 3 * row["std"]), "lower_3": float(row["mean"] - 3 * row["std"]),
            "call_price": float(row["call_price"]), "put_price": float(row["put_price"]),
            "position": direction, "stage": stage, "budget_used": budget_used,
            "equity": equity, "signal": signal,
        })
    if direction and entry_date:
        trades.append({
            "entry_date": entry_date, "exit_date": "", "side": direction, "stages": stage,
            "holding_days": len(signal_frame) - 1, "net_return": equity / entry_equity - 1,
            "max_budget_used": budget_used, "reason": "end_of_period",
        })
    metrics = _trade_summary(trades)
    # Include the mark-to-market result of an open final cycle as well.  The
    # trade table retains realized cycle returns separately for transparency.
    metrics["total_return"] = float(equity - 1.0)
    return {"strategy": strategy, "trades": trades, "metrics": metrics, "points": rows}


def analyze_pair(call_code: str, put_code: str, expiry_date: int, estimation_days: int = 120, signal_days: int = 30) -> dict:
    call = option_series(call_code, expiry_date)
    put = option_series(put_code, expiry_date)
    frame = pd.concat([call.rename("call_price"), put.rename("put_price")], axis=1).dropna()
    frame = frame[(frame.call_price > 0) & (frame.put_price > 0)].sort_index()
    minimum = estimation_days + signal_days
    base = {
        "call_code": call_code, "put_code": put_code, "observations": int(len(frame)),
        "minimum_required": minimum, "sufficient": len(frame) >= minimum,
        "status": "ok" if len(frame) >= minimum else "insufficient_data",
        "reason": "" if len(frame) >= minimum else f"فقط {len(frame)} روز معتبر مشترک؛ حداقل {minimum} روز لازم است",
    }
    if len(frame) < minimum:
        return base
    frame = frame.tail(minimum)
    train = frame.iloc[:estimation_days]
    signal = frame.iloc[estimation_days:]
    log_call = np.log(train.call_price.to_numpy())
    log_put = np.log(train.put_price.to_numpy())
    coefficients, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(log_put)), log_put]), log_call, rcond=None)
    alpha, beta = float(coefficients[0]), float(coefficients[1])
    level_call_p = _adf_pvalue(log_call)
    level_put_p = _adf_pvalue(log_put)
    diff_call_p = _adf_pvalue(np.diff(log_call))
    diff_put_p = _adf_pvalue(np.diff(log_put))
    cadf = _cadf(log_call, log_put, alpha, beta, log_call - alpha - beta * log_put)
    prerequisites = bool(level_call_p is not None and level_put_p is not None and diff_call_p is not None and diff_put_p is not None and level_call_p >= .05 and level_put_p >= .05 and diff_call_p < .05 and diff_put_p < .05)
    valid = prerequisites and cadf["p_value"] is not None and cadf["p_value"] < .05 and abs(beta) > 1e-12
    spread_source = pd.concat([train.tail(19), signal])
    spread_source["spread"] = np.log(spread_source.call_price) - alpha - beta * np.log(spread_source.put_price)
    spread_source["mean"] = spread_source.spread.rolling(20, min_periods=1).mean()
    spread_source["std"] = spread_source.spread.rolling(20, min_periods=1).std(ddof=0).fillna(0)
    spread_source["zscore"] = (spread_source["spread"] - spread_source["mean"]) / spread_source["std"].replace(0, np.nan)
    spread_source["call_return"] = spread_source.call_price.pct_change().fillna(0)
    spread_source["put_return"] = spread_source.put_price.pct_change().fillna(0)
    signal_frame = spread_source.iloc[-signal_days:].copy()
    single = _run_strategy(signal_frame, beta, "single")
    staged = _run_strategy(signal_frame, beta, "staged")
    base.update({
        "status": "valid" if valid else "prerequisite_failed" if not prerequisites else "cadf_failed",
        "reason": "" if valid else "پیش‌شرط نامانا بودن قیمت‌ها و مانا شدن تفاضل‌ها برقرار نیست" if not prerequisites else "p-value آزمون CADF کمتر از ۰٫۰۵ نیست",
        "alpha": alpha, "beta": beta, "level_call_p": level_call_p, "level_put_p": level_put_p,
        "diff_call_p": diff_call_p, "diff_put_p": diff_put_p,
        "cadf": {**cadf, "p_value_display": _format_p(cadf["p_value"])},
        "valid_for_signal": valid, "start_date": str(frame.index.min().date()), "end_date": str(frame.index.max().date()),
        "strategies": {"single": single, "staged": staged},
        "selected_strategy": "single",
    })
    return base


def analyze_selection(call_codes: list[str], put_codes: list[str], expiry_date: int, estimation_days: int, signal_days: int, strategy: str) -> dict:
    results = [analyze_pair(call, put, expiry_date, estimation_days, signal_days) for call, put in product(call_codes, put_codes)]
    for item in results:
        if item.get("strategies"):
            item["selected_strategy"] = strategy
            item["selected"] = item["strategies"][strategy]
    return {
        "expiry_date": expiry_date, "estimation_days": estimation_days, "signal_days": signal_days,
        "strategy": strategy, "call_count": len(call_codes), "put_count": len(put_codes),
        "pair_count": len(results), "valid_count": sum(item.get("valid_for_signal", False) for item in results),
        "pairs": results,
    }
