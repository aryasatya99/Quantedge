"""
Dependency Injection: Economic Calendar Use Case

Composition root untuk fitur Economic Calendar: merangkai provider
(StaticEconomicCalendarProvider -- lihat docstring-nya untuk alasan
belum memakai vendor eksternal sungguhan) yang dibungkus caching Redis,
lalu di-inject ke use case lewat FastAPI Depends().
"""

from fastapi import Depends

from app.application.use_cases.get_economic_calendar import GetEconomicCalendarUseCase
from app.core.config import get_settings
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.economic_calendar.cached_economic_calendar_repository import (
    CachedEconomicCalendarRepository,
)
from app.infrastructure.economic_calendar.static_economic_calendar_provider import (
    StaticEconomicCalendarProvider,
)

settings = get_settings()


async def get_economic_calendar_use_case(
    redis_client=Depends(get_redis_client),
) -> GetEconomicCalendarUseCase:
    """Menyediakan GetEconomicCalendarUseCase dengan repository ter-cache."""
    repository = CachedEconomicCalendarRepository(
        inner_repository=StaticEconomicCalendarProvider(),
        redis_client=redis_client,
        ttl_seconds=settings.ECONOMIC_CALENDAR_CACHE_TTL_SECONDS,
    )
    return GetEconomicCalendarUseCase(repository)
