# Stox News Collect API (Phase 1)

FastAPI service that scrapes Moneycontrol news and stores parsed article data into PostgreSQL `news_staging`.

## Project structure

This repo follows the required modular structure under `app/` with phase-2 placeholders preserved.

## Setup

1. Create and activate virtualenv:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Update `.env` with your database connection string and schema name:
   - `DATABASE_URL=postgresql://user:password@host:5432/dbname`
   - `DB_SCHEMA=stoxscoop` (or your schema name)

## Create database table manually

Run SQL script:

```bash
psql "$DATABASE_URL" -f schema_news_staging.sql
```

Or execute the script content manually in your PostgreSQL client.

## Run server (port 8005)

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8005
```

## API endpoints

- `GET /health`
- `POST /ingest`
- `POST /ingest/local-file`

### Sample ingest request

```bash
curl -X POST "http://localhost:8005/ingest" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.moneycontrol.com/news/business/markets/stocks-to-watch-today-vedanta-larsen-and-toubro-indian-hume-pipe-bajaj-finance-schaeffler-india-motilal-oswal-navin-flourine-iifl-finance-in-focus-on-30-april-13903878.html"
  }'
```

### Sample local-file ingest request (offline)

```bash
curl -X POST "http://localhost:8005/ingest/local-file" \
  -H "Content-Type: application/json" \
  -d '{
    "file_path": "/absolute/path/to/article.html",
    "source_url": "https://www.moneycontrol.com/news/business/markets/example.html"
  }'
```

## Notes

- Duplicate URL insertion is avoided using a unique URL field and duplicate checks.
- Phase 2 classification modules are intentionally placeholders for later implementation.
