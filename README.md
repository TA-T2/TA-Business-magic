# TSETMC Options Tick Data Platform

A data pipeline for collecting and serving tick-by-tick trade data from Iran's options market (TSETMC). Built as Phase 1 of the Trading Algorithms course project.

> **Note:** This project was developed with AI assistance (Claude). All code has been reviewed and understood by the team.

---

## What it does

The pipeline has 6 stages:

```
Discover → Crawl → Store Raw → Clean → Chain → Serve via API
```

1. **Discover** — finds all options instrument codes (insCodes) from TSETMC, including expired contracts
2. **Crawl** — fetches raw tick data for each (insCode, date) pair with rate limiting and retries
3. **Store raw** — saves gzipped JSON responses unchanged (`data/raw/{insCode}/{date}.json.gz`)
4. **Clean** — parses timestamps, sorts trades, drops bad rows, saves as Parquet
5. **Chain** — assembles multi-day tick chains and builds OHLCV candles
6. **API** — FastAPI server with endpoints for instruments, ticks, and candles

---

## Project structure

```
src/
  discovery/      # finds instrument codes, maintains registry
  crawl/          # fetches tick data from TSETMC
  storage/        # raw (gzip) and clean (parquet) file access
  clean/          # data cleaning and quality checks
  chain/          # tick chain assembly and candle building
  api/            # FastAPI app and routers
  utils/          # settings, logging, datetime helpers
data/
  raw/            # raw gzipped responses (gitignored)
  clean/          # cleaned parquet files (gitignored)
  fixtures/       # small sample files for tests
tests/
main.py           # CLI entry point
```

---

## Quick start

```bash
# Install dependencies
pip install -r requirements.txt

# Copy config
cp .env.example .env

# Step 1: discover all options insCodes
python main.py discover

# Step 2: crawl tick data for one instrument
python main.py crawl <insCode>

# Step 3: clean the raw data
python main.py clean <insCode>

# Step 4: start the API
python main.py serve --reload
```

Then open `http://localhost:8000` for the UI or `http://localhost:8000/docs` for the Swagger docs.

---

## Docker

```bash
docker compose up --build
```

The API will be available on port 8000. Data is mounted from `./data` so it persists.

---

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/instruments` | List all discovered instruments |
| GET | `/api/instruments/{insCode}` | Get one instrument's metadata |
| GET | `/api/ticks/{insCode}` | List available tick dates |
| GET | `/api/ticks/{insCode}/{date}` | Get clean ticks for a date |
| GET | `/api/candles/{insCode}?resolution=5T` | Get OHLCV candles |

---

## Data notes

- **Source:** TSETMC CDN API (`cdn.tsetmc.com`)
- **Coverage:** All options contracts from 1402/01/01 (2023/03/21) onward
- **Rate limit:** 2 requests/second by default (configurable via `CRAWL_RATE_LIMIT`)
- **Raw format:** `{"tradeHistory": [{"hEven": 104045, "pTran": 12, "qTitTran": 1}, ...]}`
- `hEven` is a 6-digit time integer: 104045 = 10:40:45
- Timestamps are stored in both Asia/Tehran and UTC

---

## Running tests

```bash
pytest tests/ -v
```
