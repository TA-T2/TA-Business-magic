# TSETMC Options Tick Data Platform

یه پلتفرم برای جمع‌آوری و سرو کردن داده‌های تیک-به-تیک بازار اختیار معامله ایران (TSETMC).
این پروژه فاز ۱ درس الگوریتم‌های معاملاتیه که هدفش ساخت یه pipeline کامل از داده‌ی خام تا API قابل استفاده‌ست.

> **نکته:** بخش‌هایی از این پروژه با کمک AI نوشته شده. همه‌ی کد توسط تیم بررسی و درک شده.

---

## Pipeline چطور کار می‌کنه

```
Discover → Crawl → Store Raw → Clean → Chain → API
```

**۱. Discover** — همه insCode های اختیار رو از TSETMC پیدا می‌کنه، شامل قراردادهای منقضی‌شده  
**۲. Crawl** — برای هر جفت (insCode, تاریخ) داده‌ی تیک خام می‌گیره؛ با rate limit و retry  
**۳. Store Raw** — پاسخ JSON رو بدون تغییر gzip می‌کنه: `data/raw/{insCode}/{date}.json.gz`  
**۴. Clean** — timestamp ها رو parse می‌کنه، sort می‌کنه، ردیف‌های خراب رو حذف می‌کنه، Parquet ذخیره می‌کنه  
**۵. Chain** — چند روز داده‌ی تمیز رو می‌چسبونه به هم و کندل OHLCV می‌سازه  
**۶. API** — FastAPI با endpoint هایی برای ابزارها، تیک، کندل، و گزارش کیفیت

---

## ساختار پروژه

```
src/
  discovery/      # کشف insCode، رجیستری SQLite
  crawl/          # خزش تیک با rate limit و retry
  storage/        # ذخیره‌ی raw (gzip) و clean (parquet)
  clean/          # تمیزکاری، بررسی کیفیت
  chain/          # زنجیره‌ی تیک و کندل‌ساز
  api/            # FastAPI + روترها
frontend/         # رابط کاربری تک‌صفحه‌ای
data/
  raw/            # فایل‌های gzip خام (در git نیست)
  clean/          # فایل‌های parquet تمیز (در git نیست)
  fixtures/       # نمونه‌ی کوچک برای تست
```

---

## شروع سریع

**با Docker (توصیه‌شده):**

```bash
cp .env.example .env
docker compose up --build   # Docker ≥ v23 (compose plugin)
# یا اگه نسخه قدیمی‌تر داری:
docker-compose up --build
```

API روی `http://localhost:8000` بالا میاد.  
رابط کاربری: `http://localhost:8000`  
مستندات Swagger: `http://localhost:8000/docs`

---

**بدون Docker:**

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env

# بارگذاری داده‌ی نمونه برای تست محلی
python seed.py

# اجرای API
python main.py serve
```

---

## استفاده از CLI

```bash
# کشف همه insCode ها
python main.py discover

# خزش تیک برای یک ابزار
python main.py crawl <insCode>

# تمیزکاری داده‌ی یک ابزار
python main.py clean <insCode>

# pipeline کامل برای همه‌ی ابزارها
python main.py run-all

# اجرای سرور
python main.py serve
```

---

## API Endpoints

| Endpoint | توضیح |
|----------|-------|
| `GET /api/instruments` | لیست همه‌ی ابزارها |
| `GET /api/instruments/{insCode}` | جزئیات یک ابزار |
| `GET /api/ticks/{insCode}` | تاریخ‌های موجود |
| `GET /api/ticks/{insCode}/{date}` | تیک‌های یک روز |
| `GET /api/candles/{insCode}?resolution=5T` | کندل OHLCV |
| `GET /api/quality/{insCode}` | خلاصه کیفیت |
| `GET /api/quality/{insCode}/{date}` | گزارش کیفیت یک روز |

Resolution های قابل قبول: `1T`, `5T`, `15T`, `30T`, `1H`, `1D`

---

## اجرای تست‌ها

```bash
pytest tests/
```

تست‌ها روی fixture داده (`data/fixtures/`) اجرا می‌شن و نیازی به crawl واقعی ندارن.

---

## نکته‌های مهم

- خزش سنگین رو خارج از ساعت بازار (۹ تا ۱۲:۳۰ تهران) انجام بده
- rate limit پیش‌فرض ۲ درخواست در ثانیه‌ست — بالاتر نبر
- همه‌ی اعتبارنامه‌ها در `.env` هستن که در git نیست (`.gitignore` داره)
- اگه خزش قطع شد، دوباره اجرا کن — فایل‌های موجود skip می‌شن

---

## مشارکت

هر کارت Trello یه branch جداست. برای merge، PR بزن و PR template رو پر کن.  
Push مستقیم به `main` ممنوعه.
