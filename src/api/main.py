"""FastAPI application entry point."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from src.api.routers import candles, instruments, ticks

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


@app.get("/", response_class=HTMLResponse)
async def root():
    return """
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>TSETMC Options Data Platform</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: system-ui, sans-serif; background: #0d1b2a; color: #e2e8f0; min-height: 100vh; }
    header { background: #1a2f4a; padding: 1.5rem 2rem; border-bottom: 1px solid #2d4a6e; }
    header h1 { font-size: 1.4rem; color: #60a5fa; }
    header p { color: #94a3b8; font-size: 0.9rem; margin-top: 0.3rem; }
    main { max-width: 900px; margin: 2rem auto; padding: 0 1.5rem; }
    .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 1rem; margin-top: 1.5rem; }
    .card { background: #1a2f4a; border: 1px solid #2d4a6e; border-radius: 8px; padding: 1.2rem; }
    .card h3 { color: #60a5fa; margin-bottom: 0.5rem; font-size: 1rem; }
    .card code { background: #0d1b2a; padding: 0.2rem 0.4rem; border-radius: 4px; font-size: 0.85rem; color: #a3e635; display: block; margin-top: 0.4rem; }
    .card p { color: #94a3b8; font-size: 0.85rem; margin-top: 0.3rem; }
    a { color: #60a5fa; }
    .badge { display: inline-block; background: #2d4a6e; color: #60a5fa; padding: 0.15rem 0.5rem; border-radius: 4px; font-size: 0.75rem; margin-top: 0.4rem; }
  </style>
</head>
<body>
  <header>
    <h1>TSETMC Options Tick Data Platform</h1>
    <p>پلتفرم داده‌ی تیک بازار اختیار معامله — فاز ۱</p>
  </header>
  <main>
    <p style="margin-top:1rem; color:#94a3b8;">
      داده‌های خام و تمیزشده‌ی تیک برای همه‌ی قراردادهای اختیار از سال ۱۴۰۲.
      مستندات کامل: <a href="/docs">/docs</a>
    </p>
    <div class="cards">
      <div class="card">
        <h3>Instruments</h3>
        <code>GET /api/instruments</code>
        <code>GET /api/instruments/{ins_code}</code>
        <p>لیست همه‌ی ابزارها از رجیستری</p>
        <span class="badge">registry</span>
      </div>
      <div class="card">
        <h3>Tick Data</h3>
        <code>GET /api/ticks/{ins_code}</code>
        <code>GET /api/ticks/{ins_code}/{date}</code>
        <p>داده‌های تیک تمیز برای هر روز</p>
        <span class="badge">tick</span>
      </div>
      <div class="card">
        <h3>Candles</h3>
        <code>GET /api/candles/{ins_code}?resolution=5T</code>
        <p>کندل‌های OHLCV از ۱ دقیقه تا روزانه</p>
        <span class="badge">ohlcv</span>
      </div>
    </div>
  </main>
</body>
</html>
"""


@app.get("/health")
async def health():
    return {"status": "ok"}
