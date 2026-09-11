"""
Unit Tests: RedisRateLimiter

Menggunakan FakeRedisClient (in-memory) -- cukup untuk memverifikasi
LOGIKA fixed-window counter (limit tercapai, window per-key terpisah,
identifier berbeda tidak saling memengaruhi, fail-open saat Redis
error). Test ATOMICITY sungguhan terhadap concurrent request ada di
tests/integration/test_rate_limit_concurrency.py (Redis asli).
"""

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.infrastructure.rate_limiting.redis_rate_limiter import RedisRateLimiter
from tests.fakes.fake_redis_client import FakeRedisClient


@pytest.fixture
def redis_client() -> FakeRedisClient:
    return FakeRedisClient()


@pytest.fixture
def limiter(redis_client) -> RedisRateLimiter:
    return RedisRateLimiter(redis_client)


class TestRedisRateLimiterBasicBehavior:
    async def test_allows_requests_under_the_limit(self, limiter):
        for _ in range(3):
            result = await limiter.hit("key1", window_seconds=60, max_attempts=3)
            assert result.allowed is True

    async def test_rejects_requests_over_the_limit(self, limiter):
        for _ in range(3):
            await limiter.hit("key1", window_seconds=60, max_attempts=3)

        result = await limiter.hit("key1", window_seconds=60, max_attempts=3)

        assert result.allowed is False
        assert result.current_count == 4

    async def test_retry_after_reflects_remaining_window(self, limiter):
        for _ in range(3):
            await limiter.hit("key1", window_seconds=60, max_attempts=3)

        result = await limiter.hit("key1", window_seconds=60, max_attempts=3)

        assert result.retry_after_seconds == 60

    async def test_different_keys_do_not_affect_each_other(self, limiter):
        for _ in range(3):
            await limiter.hit("user-a", window_seconds=60, max_attempts=3)

        result_a = await limiter.hit("user-a", window_seconds=60, max_attempts=3)
        result_b = await limiter.hit("user-b", window_seconds=60, max_attempts=3)

        assert result_a.allowed is False
        assert result_b.allowed is True

    async def test_window_expiry_restores_capacity(self, limiter, redis_client):
        for _ in range(3):
            await limiter.hit("key1", window_seconds=60, max_attempts=3)
        blocked = await limiter.hit("key1", window_seconds=60, max_attempts=3)
        assert blocked.allowed is False

        redis_client.expire_now("key1")

        result = await limiter.hit("key1", window_seconds=60, max_attempts=3)
        assert result.allowed is True
        assert result.current_count == 1


class TestRedisRateLimiterFailOpen:
    async def test_fails_open_when_redis_unreachable(self, monkeypatch):
        class BrokenRedisClient:
            def register_script(self, script_body):
                async def broken_script(keys, args):
                    raise RedisConnectionError("simulated redis outage")

                return broken_script

        limiter = RedisRateLimiter(BrokenRedisClient())

        result = await limiter.hit("key1", window_seconds=60, max_attempts=3)

        assert result.allowed is True
