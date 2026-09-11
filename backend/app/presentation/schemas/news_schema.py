"""
Presentation Schemas: News Response
"""

from datetime import datetime

from pydantic import BaseModel


class NewsArticleResponseSchema(BaseModel):
    """Response merepresentasikan satu artikel berita."""

    id: str
    headline: str
    summary: str
    source: str
    published_at: datetime
    category: str
    symbols: list[str]
    image_url: str | None
    article_url: str | None


class NewsListResponseSchema(BaseModel):
    """Response GET /news -- artikel di halaman ini + metadata pagination."""

    articles: list[NewsArticleResponseSchema]
    page: int
    page_size: int
    total: int
    total_pages: int
