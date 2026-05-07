import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.staging import NewsStaging
from app.scraper.moneycontrol import fetch_moneycontrol_article

logger = logging.getLogger(__name__)


def ingest_news_url(db: Session, url: str) -> tuple[NewsStaging, bool]:
    existing = db.scalar(select(NewsStaging).where(NewsStaging.url == url))
    if existing:
        logger.info("Duplicate URL detected, returning existing row: %s", url)
        return existing, True

    article = fetch_moneycontrol_article(url)
    row = NewsStaging(
        url=article["url"],
        source=article["source"],
        title=article["title"],
        published_date=article["published_date"],
        content=article["content"],
        raw_html=article["raw_html"],
        extracted_stocks=article["extracted_stocks"],
    )
    db.add(row)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(NewsStaging).where(NewsStaging.url == url))
        if existing:
            return existing, True
        raise

    db.refresh(row)
    return row, False


def ingest_parsed_article(db: Session, article: dict) -> tuple[NewsStaging, bool]:
    existing = db.scalar(select(NewsStaging).where(NewsStaging.url == article["url"]))
    if existing:
        logger.info("Duplicate URL detected, returning existing row: %s", article["url"])
        return existing, True

    row = NewsStaging(
        url=article["url"],
        source=article["source"],
        title=article["title"],
        published_date=article["published_date"],
        content=article["content"],
        raw_html=article["raw_html"],
        extracted_stocks=article["extracted_stocks"],
    )
    db.add(row)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(NewsStaging).where(NewsStaging.url == article["url"]))
        if existing:
            return existing, True
        raise

    db.refresh(row)
    return row, False
