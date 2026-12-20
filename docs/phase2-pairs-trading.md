# Phase 2 — Cointegration pairs research

## Hypothesis

Two individually non-stationary equities can share a stable long-run relation. A temporary deviation from the training-period relation may mean-revert after realistic execution costs.

## Data contract

- Daily histories are joined by common Gregorian trading date; missing days are never forward-filled.
- OHLC prices are backward-adjusted using TSETMC's `priceYesterday` reference on corporate-action days.
- Pair selection, hedge ratio, intercept and stationarity are estimated only on the training period.
- The out-of-sample period starts strictly after `split_date`.

## Statistical gate

Candidates first need at least 504 common observations and 0.65 log-price correlation. Engle–Granger OLS residuals must reject a unit root at the 5% critical value. Positive hedge ratios and half-lives between 1 and 126 sessions are retained.

## Trading rule

The spread is `log(Y) - alpha - beta*log(X)`. Its z-score uses a rolling mean and standard deviation shifted by one session. Enter at `|z| >= 2`, exit at `|z| <= 0.5`, stop at `|z| >= 4`, or close after 60 sessions. Legs are gross-normalized by `1 + |beta|`.

Default friction is 10 bps commission plus 15 bps slippage per unit of turnover and 30% annualized borrow cost on the short leg. These are simulation assumptions, not proof that short selling was historically available. Reports explicitly retain this caveat.

## Validation

Each run saves equity, trades, metrics, walk-forward folds and a 3×3 sensitivity grid. A robust result should remain acceptable around neighboring lookbacks and entry thresholds, across multiple folds, and after increasing friction.

## Commands

```bash
python main.py sync-underlyings --force
python main.py pairs-screen --train-end 2023-12-29 --limit 20
python main.py pairs-backtest IKCO SAIPA --split-date 2024-01-01
```

Artifacts are written under `DATA_DIR/research/<run-id>/` as `result.json`, `equity.csv`, `trades.csv`, `summary.md`, and `report.html`.
