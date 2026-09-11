"""
Dependency Injection: News Use Case

Composition root untuk fitur News: merangkai provider
(StaticNewsProvider -- lihat docstring-nya untuk alasan belum memakai
vendor eksternal sungguhan) yang dibungkus caching Redis, lalu
di-inject ke use case lewat FastAPI Depends(). Mengikuti pola yang
sama persis dengan economic_calendar_dependencies.py.
"""

from fastapi import Depends

from app.application.use_cases.get_news import GetNewsUseCase
from app.core.config import get_settings
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.news.cached_news_repository import CachedNewsRepository
from app.infrastructure.news.static_news_provider import StaticNewsProvider

settings = get_settings()


async def get_news_use_case(
    redis_client=Depends(get_redis_client),
) -> GetNewsUseCase:
    """Menyediakan GetNewsUseCase dengan repository ter-cache."""
    repository = CachedNewsRepository(
        inner_repository=StaticNewsProvider(),
        redis_client=redis_client,
        ttl_seconds=settings.NEWS_CACHE_TTL_SECONDS,
    )
    return GetNewsUseCase(repository)
