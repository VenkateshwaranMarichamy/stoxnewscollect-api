CREATE TABLE IF NOT EXISTS news_staging (
    id BIGSERIAL PRIMARY KEY,
    url TEXT NOT NULL UNIQUE,
    source VARCHAR(100) NOT NULL,
    title TEXT NOT NULL,
    published_date TIMESTAMPTZ NULL,
    content TEXT NOT NULL,
    raw_html TEXT NULL,
    extracted_stocks JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_news_staging_created_at ON news_staging (created_at DESC);
CREATE INDEX IF NOT EXISTS ix_news_staging_source ON news_staging (source);
 