"""FastAPI application entry point."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api.routers import candles, instruments, quality, ticks

app = FastAPI(
    title="TSETMC Options Tick Data API",
    description="Phase 1 data platform for Iranian options market tick data.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(instruments.router, prefix="/api")
app.include_router(ticks.router, prefix="/api")
app.include_router(candles.router, prefix="/api")
app.include_router(quality.router, prefix="/api")

_FRONTEND = Path(__file__).parent.parent.parent / "frontend"
if _FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=str(_FRONTEND)), name="static")


@app.get("/", include_in_schema=False)
async def root():
    index = _FRONTEND / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return {"message": "TSETMC Options Tick Data Platform", "docs": "/docs"}


@app.get("/health")
async def health():
    return {"status": "ok"}
