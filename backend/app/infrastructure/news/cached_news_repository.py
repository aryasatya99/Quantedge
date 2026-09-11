"""
Infrastructure Implementation: CachedNewsRepository

Decorator/wrapper di sekitar NewsRepository lain, mengikuti pola yang
sama persis dengan CachedEconomicCalendarRepository -- Redis dipakai
sebagai infrastruktur cache (cache-aside), supaya artikel berita TIDAK
perlu diambil ulang dari provider di setiap request. Berita finansial
memang berubah lebih sering daripada kalender ekonomi, tapi tetap tidak
perlu real-time-per-detik untuk kebutuhan halaman /news -- TTL yang
lebih pendek dari economic calendar (lihat NEWS_CACHE_TTL_SECONDS)
merefleksikan itu.

Fail-open saat Redis down/error, konsisten dengan keputusan yang sama
di RedisRateLimiter (P1-3) dan CachedEconomicCalendarRepository: cache
yang tidak reachable tidak boleh membuat fitur mati total.
"""

import json
import logging
from datetime import date, datetime

import redis.asyncio as redis

from app.domain.entities.news_article import NewsArticle
from app.domain.repositories.news_repository import NewsRepository

logger = logging.getLogger(__name__)

_CACHE_KEY_PREFIX = "news:"


class CachedNewsRepository(NewsRepository):
    """Wrapper caching Redis di sekitar NewsRepository lain."""

    def __init__(
        self,
        inner_repository: NewsRepository,
        redis_client: redis.Redis,
        ttl_seconds: int,
    ) -> None:
        self._inner = inner_repository
        self._redis = redis_client
        self._ttl_seconds = ttl_seconds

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
        """Cek cache Redis dulu; kalau miss/error, ambil dari repository asli lalu cache."""
        cache_key = self._build_cache_key(
            symbol, category, source, search, from_date, to_date, page, page_size
        )

        try:
            cached = await self._redis.get(cache_key)
        except redis.RedisError:
            logger.warning(
                "News cache: Redis tidak reachable untuk key=%s -- fail-open, "
                "ambil langsung dari provider",
                cache_key,
            )
            cached = None

        if cached is not None:
            return self._deserialize(cached)

        articles, total = await self._inner.get_news(
            symbol=symbol,
            category=category,
            source=source,
            search=search,
            from_date=from_date,
            to_date=to_date,
            page=page,
            page_size=page_size,
        )

        try:
            await self._redis.set(
                cache_key, self._serialize(articles, total), ex=self._ttl_seconds
            )
        except redis.RedisError:
            logger.warning(
                "News cache: gagal menyimpan hasil ke Redis untuk key=%s -- "
                "request tetap berhasil, hanya cache miss di request berikutnya",
                cache_key,
            )

        return articles, total

    @staticmethod
    def _build_cache_key(
        symbol: str | None,
        category: str | None,
        source: str | None,
        search: str | None,
        from_date: date | None,
        to_date: date | None,
        page: int,
        page_size: int,
    ) -> str:
        return (
            f"{_CACHE_KEY_PREFIX}"
            f"{(symbol or '*').upper()}:{(category or '*').upper()}:{(source or '*').upper()}:"
            f"{(search or '*').lower()}:{from_date.isoformat() if from_date else '*'}:"
            f"{to_date.isoformat() if to_date else '*'}:{page}:{page_size}"
        )

    @staticmethod
    def _serialize(articles: list[NewsArticle], total: int) -> str:
        return json.dumps(
            {
                "total": total,
                "articles": [
                    {
                        "id": a.id,
                        "headline": a.headline,
                        "summary": a.summary,
                        "source": a.source,
                        "published_at": a.published_at.isoformat(),
                        "category": a.category,
                        "symbols": a.symbols,
                        "image_url": a.image_url,
                        "article_url": a.article_url,
                    }
                    for a in articles
                ],
            }
        )

    @staticmethod
    def _deserialize(raw: str) -> tuple[list[NewsArticle], int]:
        data = json.loads(raw)
        articles = [
            NewsArticle(
                id=item["id"],
                headline=item["headline"],
                summary=item["summary"],
                source=item["source"],
                published_at=datetime.fromisoformat(item["published_at"]),
                category=item["category"],
                symbols=item["symbols"],
                image_url=item["image_url"],
                article_url=item["article_url"],
            )
            for item in data["articles"]
        ]
        return articles, data["total"]
