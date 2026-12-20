# TSETMC Options Tick Data Platform

Phase 2 cointegration and pairs-trading research is documented in [docs/phase2-pairs-trading.md](docs/phase2-pairs-trading.md).

A platform for collecting and serving tick-by-tick data from Iran's options market (TSETMC).
Phase 1 of the Trading Algorithms course — building a full pipeline from raw data to a usable API.

---

یه پلتفرم برای جمع‌آوری و سرو کردن داده‌های تیک-به-تیک بازار اختیار معامله ایران (TSETMC).
فاز ۱ درس الگوریتم‌های معاملاتی — ساخت یه pipeline کامل از داده‌ی خام تا API قابل استفاده.

---

## How the Pipeline Works

```
Discover → Crawl → Store Raw → Clean → Chain → API
```

**1. Discover** — finds all options insCodes from TSETMC, including expired contracts  
**2. Crawl** — fetches raw tick data for each (insCode, date) pair with rate limiting and retries  
**3. Store Raw** — saves the JSON response as-is, gzipped: `data/raw/{insCode}/{date}.json.gz`  
**4. Clean** — parses timestamps, sorts, drops bad rows, saves as Parquet  
**5. Chain** — stitches multiple days of clean data and builds OHLCV candles  
**6. API** — FastAPI with endpoints for instruments, ticks, candles, and quality reports

---

## Project Structure

```
src/
  discovery/      # insCode discovery, SQLite registry
  crawl/          # tick crawler with rate limit and retry
  storage/        # raw (gzip) and clean (parquet) storage
  clean/          # data cleaning, quality checks
  chain/          # tick chain and candle builder
  api/            # FastAPI + routers
web/              # React + Tailwind frontend (source)
frontend/dist/    # built frontend (generated, not in git — served by the API)
frontend/index.html  # legacy static fallback, used only if dist/ is missing
data/
  raw/            # raw gzip files (not in git)
  clean/          # clean parquet files (not in git)
  fixtures/       # small sample data for tests
```

---

## Quick Start

**With Docker (recommended):**

```bash
cp .env.example .env

# generate local wheels first (needed once, or when requirements change)
pip download -r requirements.txt -d wheels/ --platform manylinux2014_x86_64 --python-version 3.11 --only-binary=:all:

docker compose up --build   # Docker >= v23
# or for older Docker:
docker-compose up --build
```

برای نگهداری داده روی دیسک اصلی، مسیر میزبان را در `.env` تنظیم کنید:

```bash
HOST_DATA_DIR=/absolute/path/to/TA-data
```

دستور `docker compose up -d --build` سرویس‌های API، به‌روزرسانی زنده، کندل روزانه، پاک‌سازی تیک، کشف قرارداد، metadata و تاریخچه دارایی پایه را اجرا می‌کند. دریافت سنگین کل ریزمعاملات به‌صورت اختیاری اجرا می‌شود:

```bash
docker compose --profile backfill up -d
```

برای بررسی وضعیت:

```bash
docker compose ps
docker compose logs -f api live
```

نسخه Docker و سرویس‌های systemd یک دیتابیس مشترک دارند؛ این دو روش را هم‌زمان اجرا نکنید. برای اجرای کامل Docker ابتدا سرویس‌های محلی را متوقف کنید.

ساخت image چندمرحله‌ای است؛ React داخل مرحله Node ساخته و همراه API پایتون بسته‌بندی می‌شود، بنابراین فرانت‌اند به کانتینر جدا نیاز ندارد.

API: `http://localhost:8000`  
UI: `http://localhost:8000`  
Swagger: `http://localhost:8000/docs`

---

**Without Docker:**

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env

# load sample data for local testing
python seed.py

# build the frontend once (needed before serve, or after frontend changes)
cd web && npm install && npm run build && cd ..

python main.py serve
```

For frontend development with hot reload, run `npm run dev` inside `web/` instead — it proxies `/api` to the Python server on port 8000 (configured in `web/vite.config.ts`).

---

## CLI

```bash
# discover all options insCodes
python main.py discover

# crawl tick data for one instrument
python main.py crawl <insCode>

# clean data for one instrument
python main.py clean <insCode>

# run the full pipeline for all instruments
python main.py run-all

# resolve each option's underlying symbol to its insCode + fetch its
# full daily price history (powers the divergence insight)
python main.py sync-underlyings

# refresh the live option-market snapshot every N seconds (دیده‌بان) —
# one request per market flow updates EVERY active contract's bid/ask,
# last price, OI, and underlying price. Powers live chain, Greeks, and
# portfolio mark-to-market. Ctrl+C to stop.
python main.py live-update --interval-seconds 120

# start the API server
python main.py serve
```

### Persistent data services

Install the API, two-minute live refresh, resumable historical backfill,
underlying-price refresh, discovery, and metadata completion as user services:

```bash
python scripts/install_user_services.py
python main.py data-status
```

The services survive terminal closure and resume after login. Historical
no-data responses are stored in compact per-instrument manifests, so reruns do
not download completed dates again. Existing legacy empty files can be safely
compacted with `python main.py compact-raw`.

---

## Live data, pricing, and portfolios

Beyond the historical tick pipeline, the platform has a live layer:

- **Live snapshot** (`python main.py live-update`) — scrapes TSETMC's option
  MarketWatch endpoint, which returns every active contract's bid/ask, last
  price, open interest, and its underlying's current price in one batch call
  per market flow. Run this on a loop (or `--once` from cron) to keep prices
  current; it's independent of the historical tick crawler.
- **Whole-market snapshot** — the same live worker fetches the complete TSETMC
  MarketWatch feed in one request (prices, volume, order book, EPS and P/E).
- **Daily option baseline** — each contract's official daily index is cached
  first, so daily/weekly/monthly charts remain available even when TSETMC's
  older per-trade endpoint temporarily returns 500/502. Tick detail is filled
  independently and can be prioritized from the contract page.
- **Black-Scholes pricing** (`src/pricing/black_scholes.py`) — theoretical
  price, Greeks (delta/gamma/theta/vega/rho), and implied volatility (solved
  by bisection from the live market price). Flat risk-free rate assumption
  (`RISK_FREE_RATE` in `.env`) — there's no Iranian T-bill curve feed here.
- **Accounts & portfolios** — email/password auth (PBKDF2-SHA256 hashing,
  HMAC-signed session tokens — no external auth dependency, so the Docker
  build stays wheel-only). Users can log positions (long/short, quantity,
  entry price) and see live mark-to-market P&L, allocation, and payoff
  diagrams in the UI.
- **Set `SECRET_KEY` in `.env` before any real deployment** — the default in
  `.env.example` is for local dev only and signs every session token.

---

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /api/instruments` | list all instruments |
| `GET /api/instruments/{insCode}` | instrument detail |
| `GET /api/ticks/{insCode}` | available dates |
| `GET /api/ticks/{insCode}/{date}` | ticks for one day |
| `GET /api/candles/{insCode}?resolution=5T` | OHLCV candles |
| `GET /api/quality/{insCode}` | quality summary |
| `GET /api/quality/{insCode}/{date}` | quality report for one day |
| `GET /api/underlying/{symbol}/candles` | underlying's daily OHLCV history |
| `GET /api/underlying/{symbol}/live-chain` | live call/put chain for a symbol |
| `GET /api/insight/divergence/{insCode}` | option-vs-underlying divergence heuristic |
| `GET /api/live/status` | live snapshot freshness |
| `GET /api/live/quotes/{insCode}` | one contract's live quote |
| `GET /api/pricing/{insCode}` | Black-Scholes price + Greeks + IV |
| `GET /api/pricing/chain/{symbol}` | Greeks/IV for a whole chain (IV smile) |
| `POST /api/auth/register` / `/login` | account creation / session token |
| `GET /api/auth/me` | current user (requires `Authorization: Bearer`) |
| `GET/POST /api/portfolio`, `DELETE /api/portfolio/{id}` | portfolio CRUD + live P&L |

Supported candle resolutions: `1T`, `5T`, `15T`, `30T`, `1H`, `1D`, `1W`, `1M`

---

## Tests

```bash
pytest tests/
```

Tests run against fixture data (`data/fixtures/`) — no live crawl needed.

---

## Notes

- Run heavy crawls outside market hours (09:00–12:30 Tehran time)
- Default rate limit is 2 requests/sec — don't increase it
- All config lives in `.env` which is not tracked in git
- If a crawl is interrupted, just re-run — existing files are skipped

---

## Contributing

Each Trello card gets its own branch. Open a PR and fill in the template before merging.  
Direct pushes to `main` are not allowed.
