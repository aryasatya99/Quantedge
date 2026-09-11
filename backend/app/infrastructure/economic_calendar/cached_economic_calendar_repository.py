"""
Infrastructure Implementation: CachedEconomicCalendarRepository

Decorator/wrapper di sekitar EconomicCalendarRepository lain (mengikuti
pola yang sama seperti RedisRefreshTokenRepository -- Redis dipakai
sebagai infrastruktur cache, bukan sebagai abstraksi baru) yang
menyimpan hasil query ke Redis dengan TTL, supaya data kalender ekonomi
TIDAK perlu diambil ulang dari provider di setiap request (kalender
ekonomi jarang berubah dalam hitungan detik/menit -- beda dengan quote
harga saham yang memang harus real-time).

Cache-aside sederhana: cek Redis dulu, kalau miss ambil dari repository
di baliknya lalu simpan ke Redis. Kegagalan Redis (down/error) FAIL-OPEN
ke repository asli -- konsisten dengan keputusan fail-open yang sama
dipakai RedisRateLimiter (P1-3): cache yang tidak reachable tidak boleh
membuat fitur mati total, hanya kehilangan manfaat cache-nya.
"""

import json
import logging
from datetime import date, datetime

import redis.asyncio as redis

from app.domain.entities.economic_event import EconomicEvent, EventImpact
from app.domain.repositories.economic_calendar_repository import EconomicCalendarRepository

logger = logging.getLogger(__name__)

_CACHE_KEY_PREFIX = "economic_calendar:"


class CachedEconomicCalendarRepository(EconomicCalendarRepository):
    """Wrapper caching Redis di sekitar EconomicCalendarRepository lain."""

    def __init__(
        self,
        inner_repository: EconomicCalendarRepository,
        redis_client: redis.Redis,
        ttl_seconds: int,
    ) -> None:
        self._inner = inner_repository
        self._redis = redis_client
        self._ttl_seconds = ttl_seconds

    async def get_events(
        self,
        from_date: date,
        to_date: date,
        country: str | None = None,
        currency: str | None = None,
        impact: EventImpact | None = None,
    ) -> list[EconomicEvent]:
        """Cek cache Redis dulu; kalau miss/error, ambil dari repository asli lalu cache."""
        cache_key = self._build_cache_key(from_date, to_date, country, currency, impact)

        try:
            cached = await self._redis.get(cache_key)
        except redis.RedisError:
            logger.warning(
                "Economic calendar cache: Redis tidak reachable untuk key=%s -- "
                "fail-open, ambil langsung dari provider",
                cache_key,
            )
            cached = None

        if cached is not None:
            return self._deserialize(cached)

        events = await self._inner.get_events(from_date, to_date, country, currency, impact)

        try:
            await self._redis.set(cache_key, self._serialize(events), ex=self._ttl_seconds)
        except redis.RedisError:
            logger.warning(
                "Economic calendar cache: gagal menyimpan hasil ke Redis untuk key=%s "
                "-- request tetap berhasil, hanya cache miss di request berikutnya",
                cache_key,
            )

        return events

    @staticmethod
    def _build_cache_key(
        from_date: date,
        to_date: date,
        country: str | None,
        currency: str | None,
        impact: EventImpact | None,
    ) -> str:
        return (
            f"{_CACHE_KEY_PREFIX}{from_date.isoformat()}:{to_date.isoformat()}:"
            f"{(country or '*').upper()}:{(currency or '*').upper()}:"
            f"{impact.value if impact else '*'}"
        )

    @staticmethod
    def _serialize(events: list[EconomicEvent]) -> str:
        return json.dumps(
            [
                {
                    "id": e.id,
                    "event": e.event,
                    "country": e.country,
                    "currency": e.currency,
                    "datetime": e.datetime.isoformat(),
                    "impact": e.impact.value,
                    "previous": e.previous,
                    "forecast": e.forecast,
                    "actual": e.actual,
                    "unit": e.unit,
                    "source": e.source,
                }
                for e in events
            ]
        )

    @staticmethod
    def _deserialize(raw: str) -> list[EconomicEvent]:
        data = json.loads(raw)
        return [
            EconomicEvent(
                id=item["id"],
                event=item["event"],
                country=item["country"],
                currency=item["currency"],
                datetime=datetime.fromisoformat(item["datetime"]),
                impact=EventImpact(item["impact"]),
                previous=item["previous"],
                forecast=item["forecast"],
                actual=item["actual"],
                unit=item["unit"],
                source=item["source"],
            )
            for item in data
        ]
