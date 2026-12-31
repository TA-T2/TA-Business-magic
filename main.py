"""CLI entry point for the TSETMC tick data platform."""
from __future__ import annotations

import asyncio
import sys

import click


@click.group()
def cli():
    """TSETMC Options Data and Quantitative Research Platform."""
    pass


@cli.command("pairs-screen")
@click.option("--symbols", help="Comma-separated symbols; defaults to the full underlying universe")
@click.option("--train-end", help="Last training date, YYYY-MM-DD")
@click.option("--min-observations", default=504, show_default=True)
@click.option("--limit", default=20, show_default=True)
def pairs_screen(symbols: str | None, train_end: str | None, min_observations: int, limit: int):
    """Rank cointegrated pairs using training data only."""
    import json
    from src.research.screener import screen

    universe = [item.strip().upper() for item in symbols.split(",")] if symbols else None
    rows = screen(universe, train_end=train_end, min_observations=min_observations)[:limit]
    click.echo(json.dumps([row.to_dict() for row in rows], ensure_ascii=False, indent=2))


@cli.command("pairs-backtest")
@click.argument("symbol_y")
@click.argument("symbol_x")
@click.option("--split-date", required=True, help="Out-of-sample start, YYYY-MM-DD")
@click.option("--lookback", default=60, show_default=True)
@click.option("--entry-z", default=2.0, show_default=True)
@click.option("--exit-z", default=0.5, show_default=True)
@click.option("--stop-z", default=4.0, show_default=True)
def pairs_backtest(symbol_y: str, symbol_x: str, split_date: str, lookback: int, entry_z: float, exit_z: float, stop_z: float):
    """Run and save one out-of-sample pairs-trading experiment."""
    from src.research.backtest import BacktestConfig
    from src.research.experiment import run_experiment
    from src.research.report import build

    output = run_experiment(symbol_y.upper(), symbol_x.upper(), split_date, BacktestConfig(
        lookback=lookback, entry_z=entry_z, exit_z=exit_z, stop_z=stop_z,
    ))
    report, _ = build(output)
    click.echo(f"Saved: {output}\nReport: {report}")


@cli.command("pairs-study")
@click.option("--symbols", help="Comma-separated symbols; defaults to the full underlying universe")
@click.option("--split-date", required=True, help="Out-of-sample start, YYYY-MM-DD")
@click.option("--min-observations", default=504, show_default=True)
@click.option("--limit", default=20, show_default=True)
@click.option("--min-volume-percentile", default=0.25, show_default=True, help="Drop the least-liquid quarter of symbols by training median volume")
@click.option("--fdr-alpha", default=0.10, show_default=True, help="Benjamini-Hochberg false-discovery threshold")
@click.option("--peer-correlation", default=None, type=float, help="Optional stronger behavioral-peer correlation floor")
@click.option("--dynamic-beta", is_flag=True, help="Use a trailing, no-lookahead hedge ratio")
@click.option("--adaptive-top-k", default=8, show_default=True, help="Number of pairs selected at each walk-forward rebalance")
@click.option("--adaptive-rebalance-days", default=63, show_default=True, help="Trading days between adaptive portfolio rebalances")
@click.option("--adaptive-validation-days", default=126, show_default=True, help="Historical validation window used for ranking")
@click.option("--adaptive-min-score", default=-999.0, show_default=True, help="Minimum historical validation score required for entry")
def pairs_study(symbols: str | None, split_date: str, min_observations: int, limit: int, min_volume_percentile: float, fdr_alpha: float, peer_correlation: float | None, dynamic_beta: bool, adaptive_top_k: int, adaptive_rebalance_days: int, adaptive_validation_days: int, adaptive_min_score: float):
    """Evaluate every training-qualified pair on the untouched test period."""
    import json
    from src.research.study import run_study

    universe = [item.strip().upper() for item in symbols.split(",")] if symbols else None
    from src.research.backtest import BacktestConfig
    result = run_study(
        split_date, symbols=universe, min_observations=min_observations, limit=limit,
        min_volume_percentile=min_volume_percentile, fdr_alpha=fdr_alpha,
        peer_correlation=peer_correlation, config=BacktestConfig(dynamic_beta=dynamic_beta),
        adaptive_top_k=adaptive_top_k, adaptive_rebalance_days=adaptive_rebalance_days,
        adaptive_validation_days=adaptive_validation_days, adaptive_min_historical_score=adaptive_min_score,
    )
    output = {key: result[key] for key in ('study_id', 'candidates_found', 'evaluated', 'positive_oos_count', 'positive_oos_rate', 'average_oos_return')}
    adaptive = result.get('adaptive_scenarios', {})
    output['adaptive_net_return'] = adaptive.get('moderate_borrow_net', adaptive.get('net', {})).get('total_return')
    click.echo(json.dumps(output, ensure_ascii=False, indent=2))


@cli.command()
@click.option("--rate-limit", default=5.0, show_default=True, help="Requests per second (across all concurrent workers)")
@click.option("--concurrency", default=5, show_default=True, help="Number of parallel requests")
@click.option("--historical", is_flag=True, help="Scan every trading day since 1402/01/01 to find expired contracts")
@click.option("--start-jdate", default=14020101, show_default=True, help="Jalali start date for historical scan (yyyymmdd)")
def discover(rate_limit: float, concurrency: int, historical: bool, start_jdate: int):
    """Discover all options instrument codes from TSETMC.

    Safe to interrupt and re-run — already-saved instruments are skipped.
    """
    from src.discovery.inscode_finder import InsCodeFinder
    from src.utils.logger import configure_logging
    from src.utils.settings import settings

    configure_logging(settings.log_level)
    settings.ensure_dirs()

    finder = InsCodeFinder(rate_limit=rate_limit, concurrency=concurrency)
    new = asyncio.run(finder.run(historical=historical, start_jdate=start_jdate))
    click.echo(f"Done. {new} new instruments found.")


@cli.command()
@click.argument("ins_code")
@click.option("--force", is_flag=True, help="Re-download even if file exists")
def crawl(ins_code: str, force: bool):
    """Crawl tick data for one instrument."""
    from src.crawl.crawler import Crawler, trading_days_since
    from src.utils.logger import configure_logging
    from src.utils.settings import settings
    import jdatetime

    configure_logging(settings.log_level)
    settings.ensure_dirs()

    start = jdatetime.date(1402, 1, 1).togregorian()
    dates = trading_days_since(start)

    crawler = Crawler()
    counts = asyncio.run(
        crawler.crawl_instrument(ins_code, dates, skip_existing=not force)
    )
    click.echo(f"fetched={counts['fetched']}  skipped={counts['skipped']}  failed={counts['failed']}")


@cli.command()
@click.argument("ins_code")
@click.option("--force", is_flag=True, help="Re-clean even if parquet exists")
def clean(ins_code: str, force: bool):
    """Clean raw tick data for one instrument."""
    from src.clean import cleaner, quality
    from src.storage import clean_store, raw_store
    from src.utils.logger import configure_logging
    from src.utils.settings import settings

    configure_logging(settings.log_level)

    cleaned = 0
    for date_int in raw_store.list_dates(ins_code):
        if not force and clean_store.exists(ins_code, date_int):
            continue
        raw = raw_store.load(ins_code, date_int)
        if raw is None:
            continue
        result = cleaner.clean(raw, ins_code, date_int)
        report = quality.check(result.df, ins_code, date_int, result.dropped)
        if report.has_data:
            clean_store.save(ins_code, date_int, result.df)
            cleaned += 1

    click.echo(f"Cleaned {cleaned} days for {ins_code}.")


@cli.command("compact-raw")
@click.option("--dry-run", is_flag=True, help="Count verified empty files without removing them")
def compact_raw(dry_run: bool):
    """Compact legacy empty-day files into one resume manifest per instrument."""
    from src.storage.compact_raw import compact
    from src.utils.logger import configure_logging
    from src.utils.settings import settings

    configure_logging(settings.log_level)
    result = compact(dry_run=dry_run)
    click.echo(
        f"Instruments: {result.instruments}. Empty files: {result.empty_files}. "
        f"Real files kept: {result.kept_files}. Invalid: {result.invalid_files}."
    )


@cli.command("clean-all")
@click.option("--concurrency", default=8, show_default=True)
@click.option("--force", is_flag=True, help="Replace existing parquet files")
def clean_all(concurrency: int, force: bool):
    """Repair all missing clean tick files from downloaded raw data."""
    from src.clean.backfill import run
    from src.utils.logger import configure_logging
    from src.utils.settings import settings

    configure_logging(settings.log_level)
    settings.ensure_dirs()
    result = asyncio.run(run(concurrency=concurrency, force=force))
    click.echo(
        f"Done. total={result.total} cleaned={result.cleaned} skipped={result.skipped} "
        f"empty={result.empty} failed={result.failed}"
    )


@cli.command("data-status")
def data_status():
    """Print historical, underlying and live-data coverage as JSON."""
    import json
    from src.ops.data_status import collect

    click.echo(json.dumps(collect().to_dict(), ensure_ascii=False, indent=2))


@cli.command("audit-daily")
@click.option("--concurrency", default=8, show_default=True)
def audit_daily(concurrency: int):
    """Validate daily, weekly and monthly candles for every instrument."""
    import json
    from dataclasses import asdict
    from src.ops.audit_daily import run

    result = asyncio.run(run(concurrency=concurrency))
    click.echo(json.dumps(asdict(result), ensure_ascii=False, indent=2))


@cli.command("sync-daily")
@click.option("--limit", default=None, type=int, help="Max instruments to process")
@click.option("--concurrency", default=20, show_default=True)
@click.option("--rate-limit", default=20.0, show_default=True, help="Global requests per second")
@click.option("--force", is_flag=True, help="Replace existing baseline files")
@click.option("--active-only", is_flag=True, help="Only refresh currently active contracts")
def sync_daily(limit: int | None, concurrency: int, rate_limit: float, force: bool, active_only: bool):
    """Fetch compact daily OHLCV for every option in one request each."""
    from src.crawl.option_daily_sync import sync_all
    from src.utils.logger import configure_logging
    from src.utils.settings import settings

    configure_logging(settings.log_level)
    settings.ensure_dirs()
    result = asyncio.run(sync_all(limit=limit, concurrency=concurrency, rate_limit=rate_limit, force=force, active_only=active_only))
    click.echo(
        f"Done. total={result.total} fetched={result.fetched} with_trades={result.with_trades} "
        f"empty={result.empty} skipped={result.skipped} failed={result.failed}"
    )


@cli.command("backfill-metadata")
@click.option("--concurrency", default=5, show_default=True)
@click.option("--rate-limit", default=5.0, show_default=True, help="Global requests per second")
def backfill_metadata(concurrency: int, rate_limit: float):
    """Fill strike/full-name/expiry metadata for incomplete instruments."""
    from src.discovery.metadata_backfill import run
    from src.utils.logger import configure_logging
    from src.utils.settings import settings

    configure_logging(settings.log_level)
    result = asyncio.run(run(concurrency=concurrency, rate_limit=rate_limit))
    click.echo(f"Updated: {result.updated}. Failed: {result.failed}.")


@cli.command()
@click.option("--limit", default=None, type=int, help="Max instruments to process")
@click.option("--concurrency", default=10, show_default=True, help="Parallel instruments")
def run_all(limit: int | None, concurrency: int):
    """Run the full pipeline (crawl + clean) for all instruments — parallel."""
    from src.pipeline import run_all as _run_all
    from src.utils.logger import configure_logging
    from src.utils.settings import settings

    configure_logging(settings.log_level)
    settings.ensure_dirs()

    results = asyncio.run(_run_all(limit=limit, concurrency=concurrency))
    total_cleaned = sum(r.cleaned for r in results)
    total_failed = sum(r.failed for r in results)
    click.echo(f"Done. {len(results)} instruments. Cleaned: {total_cleaned}. Failed: {total_failed}.")


@cli.command()
@click.option("--limit", default=None, type=int, help="Max instruments (for testing)")
@click.option("--concurrency", default=200, show_default=True, help="Max parallel HTTP requests")
@click.option("--batch-size", default=500, show_default=True, help="Instruments per gather round")
@click.option("--rate-limit", default=5.0, show_default=True, help="Global requests per second")
def run_all_fast(limit: int | None, concurrency: int, batch_size: int, rate_limit: float):
    """Flat-queue crawl — faster than run-all (shared client + global semaphore).

    Baseline comparison: run-all uses 20 instruments × sequential dates.
    This uses a single semaphore across ALL (ins_code, date) pairs.
    Does NOT run the clean step — use run-all for crawl+clean.
    """
    from src.crawl.fast_crawler import run_all_fast as _run_all_fast
    from src.utils.logger import configure_logging
    from src.utils.settings import settings

    configure_logging(settings.log_level)
    settings.ensure_dirs()

    result = asyncio.run(_run_all_fast(
        limit=limit, concurrency=concurrency, batch_size=batch_size, rate_limit=rate_limit
    ))
    click.echo(
        f"Done. {result.instruments} instruments. "
        f"Fetched: {result.fetched}. Skipped: {result.skipped}. Failed: {result.failed}."
    )


@cli.command("sync-full")
@click.option("--concurrency", default=20, show_default=True)
@click.option("--rate-limit", default=5.0, show_default=True)
@click.option("--batch-size", default=100, show_default=True)
@click.option("--max-passes", default=10, show_default=True)
def sync_full(concurrency: int, rate_limit: float, batch_size: int, max_passes: int):
    """Resume tick history until complete, then build all clean files."""
    from src.clean.backfill import run as clean_all
    from src.crawl.fast_crawler import run_all_fast as crawl_all
    from src.utils.logger import configure_logging
    from src.utils.settings import settings

    configure_logging(settings.log_level)
    settings.ensure_dirs()

    async def execute() -> None:
        result = None
        for pass_number in range(1, max_passes + 1):
            click.echo(f"Crawl pass {pass_number}/{max_passes}")
            result = await crawl_all(
                concurrency=concurrency,
                batch_size=batch_size,
                rate_limit=rate_limit,
            )
            if result.failed == 0:
                break
            click.echo(f"Retrying {result.failed} transient failures in 60 seconds")
            await asyncio.sleep(60)
        if result is None or result.failed:
            raise click.ClickException(
                f"crawl still has {result.failed if result else 'unknown'} failures after {max_passes} passes"
            )
        cleaned = await clean_all(concurrency=12)
        click.echo(
            f"Complete. Raw fetched: {result.fetched}. "
            f"Cleaned: {cleaned.cleaned}. Failed: {cleaned.failed}."
        )

    asyncio.run(execute())


@cli.command()
@click.option("--concurrency", default=5, show_default=True)
@click.option("--rate-limit", default=5.0, show_default=True)
@click.option("--force", is_flag=True, help="Re-fetch price history even if already saved")
def sync_underlyings(concurrency: int, rate_limit: float, force: bool):
    """Resolve each option's underlying symbol to its insCode, then fetch
    its full daily price history. Powers the option-vs-underlying divergence
    insight. Cheap — one request per underlying for the whole price history.
    """
    from src.discovery.underlying_resolver import resolve_all
    from src.crawl.underlying_crawler import sync_all
    from src.utils.logger import configure_logging
    from src.utils.settings import settings

    configure_logging(settings.log_level)
    settings.ensure_dirs()

    resolved = asyncio.run(resolve_all(concurrency=concurrency, rate_limit=rate_limit))
    click.echo(f"Resolved {len(resolved)} underlyings to insCodes.")

    counts = asyncio.run(sync_all(concurrency=concurrency, rate_limit=rate_limit, force=force))
    click.echo(f"Price history: fetched={counts['fetched']} failed={counts['failed']}.")


@cli.command()
@click.option("--interval-seconds", default=None, type=int, help="Seconds between refreshes (default: settings.live_update_interval_seconds)")
@click.option("--once", is_flag=True, help="Refresh once and exit, instead of looping")
def live_update(interval_seconds: int | None, once: bool):
    """Refresh the live option-market snapshot (دیده‌بان) on a loop.

    One request per market flow re-fetches EVERY active option's bid/ask,
    last price, open interest, and underlying price in one shot — this is
    the fast live-data path (minutes, not hours), separate from the
    historical tick crawler. Powers the live chain, portfolio P&L, and
    Black-Scholes pricing. Ctrl+C to stop.
    """
    from src.crawl.marketwatch_scraper import refresh as refresh_options
    from src.crawl.whole_market_scraper import refresh as refresh_market
    from src.discovery.registry import InstrumentRegistry
    from src.utils.logger import configure_logging, get_logger
    from src.utils.settings import settings

    configure_logging(settings.log_level)
    settings.ensure_dirs()
    logger = get_logger("live_update")
    interval = interval_seconds or settings.live_update_interval_seconds

    async def loop() -> None:
        await InstrumentRegistry().initialize()
        while True:
            try:
                options, market = await asyncio.gather(refresh_options(), refresh_market())
                click.echo(f"[live-update] refreshed {options} options and {market} market quotes")
            except Exception as exc:
                logger.warning("live_update.error", error=str(exc))
            if once:
                return
            await asyncio.sleep(interval)

    asyncio.run(loop())


@cli.command()
@click.option("--host", default="0.0.0.0", show_default=True)
@click.option("--port", default=8000, show_default=True)
@click.option("--reload", is_flag=True, help="Enable auto-reload (dev)")
def serve(host: str, port: int, reload: bool):
    """Start the API server."""
    import uvicorn
    from src.utils.settings import settings

    uvicorn.run(
        "src.api.main:app",
        host=host,
        port=port,
        reload=reload,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    cli()
