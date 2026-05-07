# Phase 1 Plan (Kept for later phases)

## Goal

Implement only scraping + staging insertion:

- Scrape Moneycontrol article URL.
- Extract title, published date, content, source, url, stock names.
- Insert into `news_staging` with duplicate URL protection.
- Expose `POST /ingest`.

## Current implementation choices

- Table creation is manual via `schema_news_staging.sql`.
- No Alembic migration execution in phase 1.
- `POST /classify` and runtime classification are deferred.
- Phase 2 modules exist as placeholders for design continuity.

## Phase 2 design note

Use offline Ollama on Mac mini with:

- `qwen2.5:7b-instruct` (recommended start)
- `llama3.1:8b-instruct` or `mistral:7b-instruct` (alternatives)
- `qwen2.5:14b-instruct` (higher quality, more RAM)
