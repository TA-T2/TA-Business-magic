# ── Stage 1: build the React frontend ──────────────────────────────
FROM node:22-slim AS frontend
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# ── Stage 2: Python API + built frontend ────────────────────────────
FROM python:3.11-slim

WORKDIR /app

# Install dependencies from pre-built local wheels (no internet needed)
COPY wheels/ /wheels/
COPY requirements.txt .
RUN pip install --no-cache-dir --no-index --find-links /wheels -r requirements.txt

COPY . .
COPY --from=frontend /frontend/dist /app/frontend/dist

# Create data directories
RUN mkdir -p data/raw data/clean data/live data/option_daily data/underlying data/fixtures

EXPOSE 8000

CMD ["python", "main.py", "serve", "--host", "0.0.0.0", "--port", "8000"]
