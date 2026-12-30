# Phase 2 — Cointegration pairs research

## Hypothesis

Two individually non-stationary equities can share a stable long-run relation. A temporary deviation from the training-period relation may mean-revert after realistic execution costs.

## Data contract

- Daily histories are joined by common Gregorian trading date; missing days are never forward-filled.
- OHLC prices are backward-adjusted using TSETMC's `priceYesterday` reference on corporate-action days.
- Pair selection, hedge ratio, intercept and stationarity are estimated only on the training period.
- The out-of-sample period starts strictly after `split_date`.

## Statistical gate

Candidates first need at least 504 common observations and 0.65 log-price correlation. Engle–Granger OLS residuals must reject a unit root at the 5% critical value. Positive hedge ratios and half-lives between 1 and 126 sessions are retained. The recent 126-session correlation must also be at least 0.50 and may not be more than 0.15 below the training correlation; this is a simple stability gate against pairs whose relationship has already broken. When `statsmodels` is available in the research environment, the report also records the MacKinnon p-value and critical values; the dependency-light implementation remains the fallback for the base image.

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
python main.py pairs-study --split-date 2025-01-01 --min-observations 756 --limit 203
```

The batch study keeps every training-qualified pair in its output; it never ranks or removes pairs using out-of-sample returns. Its summary includes positive-rate, mean/median/best/worst out-of-sample return, Sharpe, drawdown and trade-count distributions.

Artifacts are written under `DATA_DIR/research/<run-id>/` as `result.json`, `equity.csv`, `trades.csv`, `summary.md`, and `report.html`. The full study summary is `pairs-study-*/study.json`.

## Reproducible result used for the presentation

Study command: `python main.py pairs-study --split-date 2025-01-01 --min-observations 756 --limit 203`.

The study found 141 stable training candidates and evaluated all 141 out of sample. 21 pairs were positive (14.89%); the mean return was -17.64%, the median return was -18.01%, the mean Sharpe was -0.93, the median maximum drawdown was -26.67%, and the median number of trades was 8. The best pair returned +46.48%, but it had only 12 trades and is not evidence of a general edge. Under the validation gate requiring at least 30 trades and non-negative out-of-sample performance, zero pairs passed.

This is a research result, not an investment recommendation. The appropriate conclusion is that the current rule set is not yet validated for live trading; the next iteration should investigate regime filters, execution/liquidity constraints and alternative entry/exit rules without using the held-out period for tuning.

## Five-minute presentation outline

1. **Question:** آیا فاصله‌ی قیمت دو سهم هم‌حرکت می‌تواند به یک معامله‌ی جفتی قابل آزمون تبدیل شود؟
2. **Data:** تاریخچه‌ی روزانه‌ی TSETMC، هم‌ترازسازی بر اساس تاریخ مشترک، اصلاح backward برای رویدادهای شرکتی و بدون پرکردن مصنوعی روزهای مفقود.
3. **Method:** انتخاب فقط در train؛ همبستگی، آزمون Engle–Granger، نسبت پوشش، بتا و half-life؛ سپس ورود/خروج z-score در test با کارمزد، لغزش و هزینه‌ی استقراض.
4. **Validation:** walk-forward، تحلیل حساسیت و مطالعه‌ی کامل کاندیدها؛ هیچ جفتی بر اساس بازده‌ی test انتخاب نشده است.
5. **Result:** 141 ارزیابی، 21 بازده‌ی مثبت، میانگین test برابر 17.64%-، میانه 18.01%- و صفر نتیجه‌ی تأییدشده با معیار حداقل 30 معامله.
6. **Conclusion:** زیرساخت و روش آزمایش آماده و قابل تکرار است، اما شواهد فعلی از سوددهی عمومی پشتیبانی نمی‌کند؛ این یک نتیجه‌ی صادقانه‌ی فاز دوم و مبنای بهبود بعدی است.
