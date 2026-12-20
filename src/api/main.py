"""FastAPI application entry point."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api.routers import (
    auth,
    candles,
    insight,
    instruments,
    live,
    market,
    portfolio,
    pricing,
    quality,
    research,
    ticks,
    underlying,
)

app = FastAPI(
    title="TSETMC Options Tick Data API",
    description="Phase 1 data platform for Iranian options market tick data.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(instruments.router, prefix="/api")
app.include_router(ticks.router, prefix="/api")
app.include_router(candles.router, prefix="/api")
app.include_router(quality.router, prefix="/api")
app.include_router(underlying.router, prefix="/api")
app.include_router(insight.router, prefix="/api")
app.include_router(live.router, prefix="/api")
app.include_router(market.router, prefix="/api")
app.include_router(pricing.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(portfolio.router, prefix="/api")
app.include_router(research.router, prefix="/api")

_ROOT = Path(__file__).parent.parent.parent
_DIST = _ROOT / "frontend" / "dist"  # built React app (npm run build in web/)
_LEGACY = _ROOT / "frontend"  # pre-React single-file fallback

if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(_DIST / "assets")), name="assets")
elif _LEGACY.exists():
    app.mount("/static", StaticFiles(directory=str(_LEGACY)), name="static")


@app.get("/", include_in_schema=False)
async def root():
    dist_index = _DIST / "index.html"
    if dist_index.exists():
        return FileResponse(str(dist_index))
    legacy_index = _LEGACY / "index.html"
    if legacy_index.exists():
        return FileResponse(str(legacy_index))
    return {"message": "TSETMC Options Tick Data Platform", "docs": "/docs"}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/health/data")
async def data_health():
    from src.ops.data_status import collect

    status = collect()
    live_ok = status.live_age_seconds is not None and status.live_age_seconds < 300
    return {"status": "ok" if live_ok else "degraded", **status.to_dict()}
