from datetime import datetime

from pydantic import BaseModel, HttpUrl


class IngestRequest(BaseModel):
    url: HttpUrl


class LocalFileIngestRequest(BaseModel):
    file_path: str
    source_url: str | None = None


class IngestResponse(BaseModel):
    id: int
    url: str
    source: str
    title: str
    published_date: datetime | None
    extracted_stocks: list[str]
    created_at: datetime | None
    is_duplicate: bool
