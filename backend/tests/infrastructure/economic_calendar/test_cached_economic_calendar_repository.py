"""
Unit Tests: CachedEconomicCalendarRepository

Menggunakan FakeRedisClient (in-memory) untuk memverifikasi logika
cache-aside (hit/miss, TTL, key per-filter) dan fail-open saat Redis
error -- pola sama dengan tests/infrastructure/rate_limiting (P1-3).
"""

from datetime import datetime, timedelta, timezone

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.domain.entities.economic_event import EconomicEvent, EventImpact
from app.infrastructure.economic_calendar.cached_economic_calendar_repository import (
    CachedEconomicCalendarRepository,
)
from app.domain.repositories.economic_calendar_repository import EconomicCalendarRepository
from tests.fakes.fake_redis_client import FakeRedisClient

TODAY = datetime.now(timezone.utc).date()
TTL_SECONDS = 3600


class _CountingRepository(EconomicCalendarRepository):
    """Wrapper penghitung panggilan, untuk membuktikan cache hit tidak memanggil inner lagi."""

    def __init__(self, events: list[EconomicEvent]) -> None:
        self._events = events
        self.call_count = 0

    async def get_events(self, from_date, to_date, country=None, currency=None, impact=None):
        self.call_count += 1
        return self._events


class _BrokenRedisClient:
    """Redis client yang selalu gagal, untuk menguji fail-open."""

    async def get(self, key):
        raise RedisConnectionError("simulated redis outage")

    async def set(self, key, value, ex=None):
        raise RedisConnectionError("simulated redis outage")


def _sample_event() -> EconomicEvent:
    return EconomicEvent(
        id="evt-1",
        event="CPI y/y",
        country="US",
        currency="USD",
        datetime=datetime.now(timezone.utc),
        impact=EventImpact.HIGH,
        previous=3.1,
        forecast=3.0,
        actual=None,
        unit="%",
        source="Test Source",
    )


class TestCachedEconomicCalendarRepositoryCaching:
    async def test_cache_miss_calls_inner_repository(self):
        inner = _CountingRepository([_sample_event()])
        redis_client = FakeRedisClient()
        repo = CachedEconomicCalendarRepository(inner, redis_client, TTL_SECONDS)

        results = await repo.get_events(TODAY, TODAY)

        assert inner.call_count == 1
        assert len(results) == 1
        assert results[0].id == "evt-1"

    async def test_cache_hit_does_not_call_inner_repository_again(self):
        inner = _CountingRepository([_sample_event()])
        redis_client = FakeRedisClient()
        repo = CachedEconomicCalendarRepository(inner, redis_client, TTL_SECONDS)

        await repo.get_events(TODAY, TODAY)
        await repo.get_events(TODAY, TODAY)

        assert inner.call_count == 1

    async def test_different_filters_produce_different_cache_keys(self):
        inner = _CountingRepository([_sample_event()])
        redis_client = FakeRedisClient()
        repo = CachedEconomicCalendarRepository(inner, redis_client, TTL_SECONDS)

        await repo.get_events(TODAY, TODAY, country="US")
        await repo.get_events(TODAY, TODAY, country="EU")

        assert inner.call_count == 2

    async def test_cached_value_is_stored_with_correct_ttl(self):
        inner = _CountingRepository([_sample_event()])
        redis_client = FakeRedisClient()
        repo = CachedEconomicCalendarRepository(inner, redis_client, TTL_SECONDS)

        await repo.get_events(TODAY, TODAY)

        keys = list(redis_client._storage.keys())
        assert len(keys) == 1
        assert await redis_client.ttl(keys[0]) == TTL_SECONDS

    async def test_deserialized_event_matches_original(self):
        original = _sample_event()
        inner = _CountingRepository([original])
        redis_client = FakeRedisClient()
        repo = CachedEconomicCalendarRepository(inner, redis_client, TTL_SECONDS)

        await repo.get_events(TODAY, TODAY)
        cached_results = await repo.get_events(TODAY, TODAY)

        assert cached_results[0].id == original.id
        assert cached_results[0].impact == original.impact
        assert cached_results[0].actual is None


class TestCachedEconomicCalendarRepositoryFailOpen:
    async def test_falls_back_to_inner_repository_when_redis_get_fails(self):
        inner = _CountingRepository([_sample_event()])
        repo = CachedEconomicCalendarRepository(inner, _BrokenRedisClient(), TTL_SECONDS)

        results = await repo.get_events(TODAY, TODAY)

        assert inner.call_count == 1
        assert len(results) == 1

    async def test_does_not_raise_when_redis_set_fails(self):
        inner = _CountingRepository([_sample_event()])
        repo = CachedEconomicCalendarRepository(inner, _BrokenRedisClient(), TTL_SECONDS)

        results = await repo.get_events(TODAY, TODAY)

        assert len(results) == 1
