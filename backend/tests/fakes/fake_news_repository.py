"""
Fake Repository: FakeNewsRepository

Implementasi in-memory dari NewsRepository untuk testing, mendukung
penyisipan artikel manual (`add_article`) dan simulasi error provider
(`fail_with_provider_error`) -- dipakai untuk membuktikan router
menerjemahkan NewsProviderError menjadi HTTP 502 tanpa membocorkan
detail internal. Mengikuti pola yang sama dengan
FakeEconomicCalendarRepository.
"""

from datetime import date

from app.domain.entities.news_article import NewsArticle
from app.domain.exceptions.domain_exceptions import NewsProviderError
from app.domain.repositories.news_repository import NewsRepository


class FakeNewsRepository(NewsRepository):
    """Implementasi in-memory NewsRepository, khusus untuk testing."""

    def __init__(self) -> None:
        self._articles: list[NewsArticle] = []
        self._should_fail = False

    def add_article(self, article: NewsArticle) -> None:
        self._articles.append(article)

    def fail_with_provider_error(self) -> None:
        """Simulasikan provider eksternal gagal (mis. timeout/HTTP error)."""
        self._should_fail = True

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
        if self._should_fail:
            raise NewsProviderError("Simulated provider failure")

        search_lower = search.lower() if search else None

        filtered = [
            a
            for a in self._articles
            if (symbol is None or symbol.upper() in [s.upper() for s in a.symbols])
            and (category is None or a.category.upper() == category.upper())
            and (source is None or a.source.upper() == source.upper())
            and (
                search_lower is None
                or search_lower in a.headline.lower()
                or search_lower in a.summary.lower()
            )
            and (from_date is None or a.published_at.date() >= from_date)
            and (to_date is None or a.published_at.date() <= to_date)
        ]
        filtered.sort(key=lambda a: a.published_at, reverse=True)

        total = len(filtered)
        start = (page - 1) * page_size
        end = start + page_size
        return filtered[start:end], total
