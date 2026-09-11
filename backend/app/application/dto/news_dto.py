"""
Application DTOs untuk News Use Case
"""

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class GetNewsInput:
    """Input untuk GetNewsUseCase."""

    symbol: str | None = None
    category: str | None = None
    source: str | None = None
    search: str | None = None
    from_date: date | None = None
    to_date: date | None = None
    page: int = 1
    page_size: int = 20


@dataclass(frozen=True)
class NewsArticleOutput:
    """Output merepresentasikan satu artikel berita."""

    id: str
    headline: str
    summary: str
    source: str
    published_at: datetime
    category: str
    symbols: list[str]
    image_url: str | None
    article_url: str | None


@dataclass(frozen=True)
class GetNewsOutput:
    """Output berisi artikel di halaman ini beserta metadata pagination."""

    articles: list[NewsArticleOutput]
    page: int
    page_size: int
    total: int

    @property
    def total_pages(self) -> int:
        if self.total == 0:
            return 0
        return (self.total + self.page_size - 1) // self.page_size
