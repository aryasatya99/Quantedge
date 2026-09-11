"""
Integration Tests: RedisRateLimiter concurrency (P1-3)

Regression test untuk memastikan increment counter rate-limit BENAR-BENAR
atomik terhadap request konkuren sungguhan -- FakeRedisClient in-memory
(dipakai di unit test) tidak bisa membuktikan ini (tidak ada I/O nyata
yang bisa diinterleave di antara INCR dan EXPIRE). Pola test ini sama
persis dengan tests/integration/test_add_holding_concurrency.py (P1-2):
WAJIB pakai Redis sungguhan, di-skip otomatis kalau tidak reachable.

Kalau Lua script TIDAK atomik (mis. diimplementasikan naif sebagai
GET->increment di Python->SET terpisah), N request konkuren akan
menghasilkan counter akhir < N (sebagian increment hilang -- race yang
sama persis kelasnya dengan lost-update P1-2, hanya di Redis bukan
Postgres).
"""

import asyncio
import uuid

import pytest
import redis.asyncio as redis
from fastapi import HTTPException
from redis.exceptions import ConnectionError as RedisConnectionError

from app.core.config import get_settings
from app.presentation.dependencies.rate_limit_dependencies import (
    rate_limit_backtest,
    rate_limit_factor_model,
)
from app.infrastructure.rate_limiting.redis_rate_limiter import RedisRateLimiter

settings = get_settings()


async def _redis_reachable() -> bool:
    client = redis.from_url(settings.REDIS_URL, decode_responses=True)
    try:
        await client.ping()
        return True
    except RedisConnectionError:
        return False
    finally:
        await client.aclose()


@pytest.fixture
async def redis_client():
    if not await _redis_reachable():
        pytest.skip(
            "Redis tidak reachable di REDIS_URL saat ini -- test integrasi "
            "concurrency rate limiter P1-3 dilewati."
        )

    client = redis.from_url(settings.REDIS_URL, decode_responses=True)
    yield client
    await client.aclose()


class TestRateLimitConcurrencyRealRedis:
    async def test_concurrent_hits_produce_exact_atomic_count(self, redis_client):
        """
        20 'request' konkuren memukul key yang sama -- counter akhir
        (dibaca langsung dari Redis, bukan dari hasil hit() individual)
        HARUS persis 20. Kalau ada increment yang hilang karena race,
        angkanya akan lebih kecil dari 20.
        """
        key = f"ratelimit:concurrency-test:{uuid.uuid4()}"
        limiter = RedisRateLimiter(redis_client)

        await asyncio.gather(
            *[limiter.hit(key, window_seconds=60, max_attempts=1000) for _ in range(20)]
        )

        final_count = await redis_client.get(key)
        assert int(final_count) == 20

    async def test_ttl_is_set_exactly_once_despite_concurrent_first_hits(self, redis_client):
        """
        Beberapa request konkuren yang SEMUANYA jadi kandidat "increment
        pertama" (key belum ada sebelumnya) -- TTL harus tetap ter-set
        dengan benar (bukan hilang/ter-overwrite jadi tanpa TTL sama
        sekali, yang berarti key jadi permanent lockout selamanya).
        """
        key = f"ratelimit:concurrency-ttl-test:{uuid.uuid4()}"
        limiter = RedisRateLimiter(redis_client)

        await asyncio.gather(
            *[limiter.hit(key, window_seconds=60, max_attempts=1000) for _ in range(10)]
        )

        ttl = await redis_client.ttl(key)
        assert 0 < ttl <= 60

    async def test_concurrent_hits_correctly_enforce_limit_boundary(self, redis_client):
        """
        Skenario paling relevan untuk brute-force protection sungguhan:
        max_attempts=5, 10 request konkuren -- HARUS PERSIS 5 yang
        allowed=True dan 5 yang allowed=False, tidak lebih/kurang (kalau
        race terjadi, bisa ada lebih dari 5 yang lolos).
        """
        key = f"ratelimit:concurrency-boundary-test:{uuid.uuid4()}"
        limiter = RedisRateLimiter(redis_client)

        results = await asyncio.gather(
            *[limiter.hit(key, window_seconds=60, max_attempts=5) for _ in range(10)]
        )

        allowed_count = sum(1 for r in results if r.allowed)
        assert allowed_count == 5


class _FakeClientAddr:
    def __init__(self, host: str) -> None:
        self.host = host


class _FakeRequest:
    def __init__(self, ip: str) -> None:
        self.client = _FakeClientAddr(ip)


class TestComputeHeavyRateLimitConcurrencyRealRedis:
    """
    Phase 4 (concurrency audit): the new compute-heavy rate-limit
    dependencies (rate_limit_dependencies.py, added for /backtest, /ml,
    /market-data/historical, CAPM/Fama-French/Factor Model) reuse the
    SAME _enforce -> RedisRateLimiter.hit atomic path already proven
    atomic above -- this class proves that guarantee holds for the
    actual dependency callables (IP-keyed and user_id-keyed), not just
    the low-level limiter, under genuine concurrent Redis I/O.
    """

    async def test_concurrent_hits_on_same_ip_key_enforce_exact_boundary(self, redis_client):
        """
        max_attempts requests concurrently on the SAME IP -- exactly
        max_attempts must succeed, the rest 429. No simultaneous request
        can sneak past the limit through a race in the increment.
        """
        request = _FakeRequest(f"10.99.{uuid.uuid4().int % 255}.1")
        max_attempts = settings.RATE_LIMIT_BACKTEST_MAX_ATTEMPTS
        total_requests = max_attempts + 10

        results = await asyncio.gather(
            *[
                rate_limit_backtest(request=request, redis_client=redis_client)
                for _ in range(total_requests)
            ],
            return_exceptions=True,
        )

        successes = [r for r in results if r is None]
        blocked = [r for r in results if isinstance(r, HTTPException)]
        assert len(successes) == max_attempts
        assert len(blocked) == total_requests - max_attempts
        assert all(r.status_code == 429 for r in blocked)
        assert all("Retry-After" in r.headers for r in blocked)

    async def test_concurrent_requests_from_different_ips_remain_isolated(self, redis_client):
        """
        Two different IPs each independently hammering the backtest
        endpoint concurrently must not affect each other's quota --
        proves the same-user-cannot-bypass-via-simultaneous-requests
        property extends to genuinely different keys too (no
        cross-contamination through a shared/misused Lua key).
        """
        max_attempts = settings.RATE_LIMIT_BACKTEST_MAX_ATTEMPTS
        request_a = _FakeRequest(f"10.98.{uuid.uuid4().int % 255}.1")
        request_b = _FakeRequest(f"10.97.{uuid.uuid4().int % 255}.1")

        results_a, results_b = await asyncio.gather(
            asyncio.gather(
                *[
                    rate_limit_backtest(request=request_a, redis_client=redis_client)
                    for _ in range(max_attempts)
                ],
                return_exceptions=True,
            ),
            asyncio.gather(
                *[
                    rate_limit_backtest(request=request_b, redis_client=redis_client)
                    for _ in range(max_attempts)
                ],
                return_exceptions=True,
            ),
        )

        # Each IP independently exhausts its OWN full quota -- neither IP's
        # concurrent burst should have stolen counter slots from the other.
        assert all(r is None for r in results_a)
        assert all(r is None for r in results_b)

    async def test_concurrent_requests_from_different_users_remain_isolated(self, redis_client):
        """Same guarantee as above, but for the user_id-keyed variant (Factor Model)."""
        max_attempts = settings.RATE_LIMIT_FACTOR_MODEL_MAX_ATTEMPTS
        user_a = uuid.uuid4()
        user_b = uuid.uuid4()

        results_a, results_b = await asyncio.gather(
            asyncio.gather(
                *[
                    rate_limit_factor_model(user_id=user_a, redis_client=redis_client)
                    for _ in range(max_attempts)
                ],
                return_exceptions=True,
            ),
            asyncio.gather(
                *[
                    rate_limit_factor_model(user_id=user_b, redis_client=redis_client)
                    for _ in range(max_attempts)
                ],
                return_exceptions=True,
            ),
        )

        assert all(r == user_a for r in results_a)
        assert all(r == user_b for r in results_b)
