import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.news import IngestRequest, IngestResponse, LocalFileIngestRequest
from app.scraper.moneycontrol import parse_moneycontrol_article
from app.services.ingestion import ingest_news_url, ingest_parsed_article

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/ingest", response_model=IngestResponse, status_code=status.HTTP_201_CREATED)
def ingest(request: IngestRequest, db: Session = Depends(get_db)) -> IngestResponse:
    try:
        row, is_duplicate = ingest_news_url(db=db, url=str(request.url))
        return IngestResponse(
            id=row.id,
            url=row.url,
            source=row.source,
            title=row.title,
            published_date=row.published_date,
            extracted_stocks=row.extracted_stocks,
            created_at=row.created_at,
            is_duplicate=is_duplicate,
        )
    except Exception as exc:
        logger.exception("Failed to ingest URL: %s", request.url)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest article: {exc}",
        ) from exc


@router.post("/ingest/local-file", response_model=IngestResponse, status_code=status.HTTP_201_CREATED)
def ingest_local_file(request: LocalFileIngestRequest, db: Session = Depends(get_db)) -> IngestResponse:
    try:
        file_path = Path(request.file_path).expanduser().resolve()
        if not file_path.exists() or not file_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File not found: {file_path}",
            )

        html = file_path.read_text(encoding="utf-8", errors="ignore")
        article = parse_moneycontrol_article(
            request.source_url or f"file://{file_path}",
            html,
        )
        row, is_duplicate = ingest_parsed_article(db=db, article=article)
        return IngestResponse(
            id=row.id,
            url=row.url,
            source=row.source,
            title=row.title,
            published_date=row.published_date,
            extracted_stocks=row.extracted_stocks,
            created_at=row.created_at,
            is_duplicate=is_duplicate,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to ingest local file: %s", request.file_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest local file: {exc}",
        ) from exc
