"""
Use Case: GetNewsUseCase

Mengorkestrasi alur pengambilan artikel berita pasar dengan filter &
pagination. Stateless -- tidak memerlukan autentikasi maupun database
milik QuantEdge (data selalu berasal dari repository/provider
eksternal, mirip GetEconomicCalendarUseCase).
"""

from app.application.dto.news_dto import GetNewsInput, GetNewsOutput, NewsArticleOutput
from app.domain.exceptions.domain_exceptions import InvalidDateRangeError, InvalidPaginationError
from app.domain.repositories.news_repository import NewsRepository

_MAX_PAGE_SIZE = 100


class GetNewsUseCase:
    """Use case untuk mengambil artikel berita pasar finansial."""

    def __init__(self, news_repository: NewsRepository) -> None:
        self._repository = news_repository

    async def execute(self, input_data: GetNewsInput) -> GetNewsOutput:
        """Menjalankan alur pengambilan berita, mengembalikan halaman hasil + metadata."""
        if input_data.from_date and input_data.to_date and input_data.from_date > input_data.to_date:
            raise InvalidDateRangeError(
                f"Tanggal awal ({input_data.from_date}) tidak boleh setelah "
                f"tanggal akhir ({input_data.to_date})"
            )
        if input_data.page < 1:
            raise InvalidPaginationError(f"page harus >= 1, diterima: {input_data.page}")
        if not (1 <= input_data.page_size <= _MAX_PAGE_SIZE):
            raise InvalidPaginationError(
                f"page_size harus antara 1 dan {_MAX_PAGE_SIZE}, diterima: {input_data.page_size}"
            )

        articles, total = await self._repository.get_news(
            symbol=input_data.symbol,
            category=input_data.category,
            source=input_data.source,
            search=input_data.search,
            from_date=input_data.from_date,
            to_date=input_data.to_date,
            page=input_data.page,
            page_size=input_data.page_size,
        )

        return GetNewsOutput(
            articles=[
                NewsArticleOutput(
                    id=a.id,
                    headline=a.headline,
                    summary=a.summary,
                    source=a.source,
                    published_at=a.published_at,
                    category=a.category,
                    symbols=a.symbols,
                    image_url=a.image_url,
                    article_url=a.article_url,
                )
                for a in articles
            ],
            page=input_data.page,
            page_size=input_data.page_size,
            total=total,
        )
