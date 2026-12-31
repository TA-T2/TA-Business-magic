"""Portable HTML and Markdown reports for research runs."""
from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd


def _polyline(values: pd.Series, width: int = 900, height: int = 240) -> str:
    clean = values.astype(float).replace([float("inf"), float("-inf")], pd.NA).dropna()
    if len(clean) < 2:
        return ""
    low, high = float(clean.min()), float(clean.max())
    span = high - low or 1
    points = " ".join(f"{i * width / (len(clean)-1):.1f},{height - (v-low)*height/span:.1f}" for i, v in enumerate(clean))
    return f'<svg viewBox="0 0 {width} {height}" role="img"><polyline points="{points}" fill="none" stroke="currentColor" stroke-width="2"/></svg>'


def _spread_chart(equity: pd.DataFrame, trades: pd.DataFrame, width: int = 900, height: int = 240) -> str:
    values = equity["spread"].astype(float)
    low, high = float(values.min()), float(values.max())
    span = high - low or 1
    dates = {str(value)[:10]: i for i, value in enumerate(equity["date"])}
    def point(date: str, color: str) -> str:
        index = dates.get(str(date)[:10])
        if index is None:
            return ""
        x = index * width / max(len(values) - 1, 1)
        y = height - (float(values.iloc[index]) - low) * height / span
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{color}" stroke="#0b1220" stroke-width="2"/>'
    markers = "".join(point(row.entry_date, "#f6c453") + point(row.exit_date, "#fb7185") for row in trades.itertuples())
    line = _polyline(values, width, height).replace("</svg>", "")
    return f"{line}{markers}</svg>"


def build(run_dir: Path) -> tuple[Path, Path]:
    payload = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
    equity = pd.read_csv(run_dir / "equity.csv")
    trades = pd.read_csv(run_dir / "trades.csv")
    metrics = payload["metrics"]
    scenarios = payload.get("scenarios", {})
    scenario_rows = "".join(
        f"<div class=\"card\">{html.escape(name)}<br><b>{float(value.get('total_return', 0)):.2%}</b></div>"
        for name, value in scenarios.items()
    )
    rows = "".join(
        f"<tr><td>{html.escape(str(row.entry_date))}</td><td>{html.escape(str(row.exit_date))}</td><td>{row.net_return:.2%}</td><td>{html.escape(str(row.reason))}</td></tr>"
        for row in trades.itertuples()
    )
    document = f"""<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><title>{payload['run_id']}</title>
<style>body{{font-family:system-ui;background:#0b1220;color:#e5e7eb;margin:0;padding:32px}}main{{max-width:1100px;margin:auto}}.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}.card,section{{background:#111c2f;border:1px solid #26354d;border-radius:14px;padding:18px;margin:14px 0}}b{{font-size:1.5rem}}svg{{width:100%;height:240px;color:#36d399}}table{{width:100%;border-collapse:collapse}}td,th{{padding:8px;border-bottom:1px solid #26354d}}@media(max-width:700px){{.grid{{grid-template-columns:1fr 1fr}}}}</style>
<main><h1>گزارش معاملهٔ جفتی {payload['symbols'][0]} / {payload['symbols'][1]}</h1><p>آموزش تا {payload['split_date']}؛ نتایج بعد از هزینه و بدون استفاده از آینده.</p>
<div class="grid"><div class="card">بازده خالص<br><b>{metrics['total_return']:.2%}</b></div><div class="card">شارپ<br><b>{metrics['sharpe']:.2f}</b></div><div class="card">افت سرمایه<br><b>{metrics['max_drawdown']:.2%}</b></div><div class="card">معامله<br><b>{metrics['trade_count']}</b></div>{scenario_rows}</div>
<section><h2>فاصله و نقاط ورود/خروج</h2><p>ورود: زرد · خروج: قرمز</p>{_spread_chart(equity, trades)}</section><section><h2>ارزش سرمایه پس از هزینه‌ها</h2>{_polyline(equity['equity'])}</section>
<section><h2>معاملات</h2><table><thead><tr><th>ورود</th><th>خروج</th><th>بازده خالص</th><th>دلیل خروج</th></tr></thead><tbody>{rows}</tbody></table></section></main></html>"""
    html_path = run_dir / "report.html"
    html_path.write_text(document, encoding="utf-8")
    summary = f"""# {payload['run_id']}\n\n- Pair: {' / '.join(payload['symbols'])}\n- Split: {payload['split_date']}\n- Net return: {metrics['total_return']:.2%}\n- Max drawdown: {metrics['max_drawdown']:.2%}\n- Sharpe: {metrics['sharpe']:.2f}\n- Trades: {metrics['trade_count']}\n- Short-sale assumption: simulated with {payload['config']['annual_borrow_rate']:.1%} annual borrow cost.\n"""
    md_path = run_dir / "summary.md"
    md_path.write_text(summary, encoding="utf-8")
    return html_path, md_path
