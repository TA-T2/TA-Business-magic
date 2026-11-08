FROM python:3.11-slim

WORKDIR /app

# Install dependencies from pre-built local wheels (no internet needed)
COPY wheels/ /wheels/
COPY requirements.txt .
RUN pip install --no-cache-dir --no-index --find-links /wheels -r requirements.txt

COPY . .

# Create data directories
RUN mkdir -p data/raw data/clean data/fixtures

EXPOSE 8000

CMD ["python", "main.py", "serve", "--host", "0.0.0.0", "--port", "8000"]
