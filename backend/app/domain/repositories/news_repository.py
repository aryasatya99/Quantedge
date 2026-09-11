"""
Repository Interface: NewsRepository

Abstraksi untuk mengambil artikel berita pasar dari provider eksternal,
mengikuti pola yang sama dengan EconomicCalendarRepository/
MarketDataRepository -- implementasi konkret (mis. vendor tertentu, atau
layer caching di depannya) tidak pernah bocor ke use case/domain.
"""

from abc import ABC, abstractmethod
from datetime import date

from app.domain.entities.news_article import NewsArticle


class NewsRepository(ABC):
    """Kontrak abstrak untuk mengambil artikel berita pasar finansial."""

    @abstractmethod
    async def get_news(
        self,
        symbol: str | None = None,
        category: str | None = None,
        source: str | None = None,
        search: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[NewsArticle], int]:
        """
        Mengambil artikel berita sesuai filter, dengan pagination.

        Mengembalikan tuple (artikel di halaman ini, total artikel yang
        cocok dengan filter SEBELUM pagination) -- total dibutuhkan
        use case untuk menyusun metadata pagination di response.
        """
        raise NotImplementedError
