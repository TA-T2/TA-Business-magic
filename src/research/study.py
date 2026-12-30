"""Batch evaluation that keeps the full candidate universe visible."""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from statistics import median

from src.research.backtest import BacktestConfig
from src.research.experiment import run_experiment
from src.research.report import build
from src.research.screener import PairCandidate, screen
from src.utils.settings import settings


def run_study(
    split_date: str,
    *,
    symbols: list[str] | None = None,
    limit: int = 20,
    min_observations: int = 504,
    config: BacktestConfig | None = None,
) -> dict:
    candidates = screen(symbols, train_end=split_date, min_observations=min_observations)
    selected = candidates[:limit]
    evaluated: list[dict] = []
    failures: list[dict] = []
    for candidate in selected:
        try:
            path = run_experiment(
                candidate.symbol_y, candidate.symbol_x, split_date, config,
                label=f"{candidate.symbol_y}-{candidate.symbol_x}-study",
            )
            build(path)
            result = json.loads((path / "result.json").read_text(encoding="utf-8"))
            evaluated.append({"candidate": candidate.to_dict(), "result_dir": str(path), "metrics": result["metrics"], "verdict": result["verdict"]})
        except Exception as exc:
            failures.append({"pair": [candidate.symbol_y, candidate.symbol_x], "error": str(exc)})
    total = sum(item["metrics"]["total_return"] for item in evaluated)
    average = total / len(evaluated) if evaluated else 0.0
    positive = sum(item["metrics"]["total_return"] > 0 for item in evaluated)
    returns = [item["metrics"]["total_return"] for item in evaluated]
    sharpes = [item["metrics"].get("sharpe", 0.0) for item in evaluated]
    drawdowns = [item["metrics"].get("max_drawdown", 0.0) for item in evaluated]
    trades = [item["metrics"].get("trade_count", 0) for item in evaluated]
    summary = {
        "study_id": f"pairs-study-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        "split_date": split_date,
        "universe_size": len(symbols) if symbols else None,
        "candidates_found": len(candidates),
        "evaluated": len(evaluated),
        "positive_oos_count": positive,
        "positive_oos_rate": positive / len(evaluated) if evaluated else 0.0,
        "average_oos_return": average,
        "median_oos_return": median(returns) if returns else 0.0,
        "best_oos_return": max(returns) if returns else 0.0,
        "worst_oos_return": min(returns) if returns else 0.0,
        "average_sharpe": sum(sharpes) / len(sharpes) if sharpes else 0.0,
        "median_max_drawdown": median(drawdowns) if drawdowns else 0.0,
        "median_trade_count": median(trades) if trades else 0.0,
        "candidate_screen": [candidate.to_dict() for candidate in candidates],
        "evaluated_pairs": evaluated,
        "failures": failures,
        "note": "All candidates passing the training gate are included; no pair was selected using out-of-sample results.",
    }
    output = settings.research_dir / summary["study_id"]
    output.mkdir(parents=True, exist_ok=False)
    (output / "study.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary
