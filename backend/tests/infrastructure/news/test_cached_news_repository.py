"""
Unit Tests: CachedNewsRepository

Menggunakan FakeRedisClient (in-memory) untuk memverifikasi logika
cache-aside (hit/miss, TTL, key per-filter) dan fail-open saat Redis
error -- pola sama dengan test_cached_economic_calendar_repository.py.
"""

from datetime import datetime, timezone

from redis.exceptions import ConnectionError as RedisConnectionError

from app.domain.entities.news_article import NewsArticle
from app.domain.repositories.news_repository import NewsRepository
from app.infrastructure.news.cached_news_repository import CachedNewsRepository
from tests.fakes.fake_redis_client import FakeRedisClient

TTL_SECONDS = 300


class _CountingRepository(NewsRepository):
    """Wrapper penghitung panggilan, untuk membuktikan cache hit tidak memanggil inner lagi."""

    def __init__(self, articles: list[NewsArticle], total: int) -> None:
        self._articles = articles
        self._total = total
        self.call_count = 0

    async def get_news(self, **kwargs):
        self.call_count += 1
        return self._articles, self._total


class _BrokenRedisClient:
    """Redis client yang selalu gagal, untuk menguji fail-open."""

    async def get(self, key):
        raise RedisConnectionError("simulated redis outage")

    async def set(self, key, value, ex=None):
        raise RedisConnectionError("simulated redis outage")


def _sample_article() -> NewsArticle:
    return NewsArticle(
        id="art-1",
        headline="Fed Signals Rate Cut",
        summary="Federal Reserve hints at policy easing.",
        source="Reuters",
        published_at=datetime.now(timezone.utc),
        category="Central Banks",
        symbols=[],
        image_url=None,
        article_url="https://example.com/article",
    )


class TestCachedNewsRepositoryCaching:
    async def test_cache_miss_calls_inner_repository(self):
        inner = _CountingRepository([_sample_article()], total=1)
        redis_client = FakeRedisClient()
        repo = CachedNewsRepository(inner, redis_client, TTL_SECONDS)

        articles, total = await repo.get_news()

        assert inner.call_count == 1
        assert len(articles) == 1
        assert total == 1

    async def test_cache_hit_does_not_call_inner_repository_again(self):
        inner = _CountingRepository([_sample_article()], total=1)
        redis_client = FakeRedisClient()
        repo = CachedNewsRepository(inner, redis_client, TTL_SECONDS)

        await repo.get_news()
        await repo.get_news()

        assert inner.call_count == 1

    async def test_different_filters_produce_different_cache_keys(self):
        inner = _CountingRepository([_sample_article()], total=1)
        redis_client = FakeRedisClient()
        repo = CachedNewsRepository(inner, redis_client, TTL_SECONDS)

        await repo.get_news(category="Technology")
        await repo.get_news(category="Macro")

        assert inner.call_count == 2

    async def test_different_pages_produce_different_cache_keys(self):
        inner = _CountingRepository([_sample_article()], total=1)
        redis_client = FakeRedisClient()
        repo = CachedNewsRepository(inner, redis_client, TTL_SECONDS)

        await repo.get_news(page=1)
        await repo.get_news(page=2)

        assert inner.call_count == 2

    async def test_cached_value_is_stored_with_correct_ttl(self):
        inner = _CountingRepository([_sample_article()], total=1)
        redis_client = FakeRedisClient()
        repo = CachedNewsRepository(inner, redis_client, TTL_SECONDS)

        await repo.get_news()

        keys = list(redis_client._storage.keys())
        assert len(keys) == 1
        assert await redis_client.ttl(keys[0]) == TTL_SECONDS

    async def test_ttl_expiry_triggers_refetch_from_inner(self):
        inner = _CountingRepository([_sample_article()], total=1)
        redis_client = FakeRedisClient()
        repo = CachedNewsRepository(inner, redis_client, TTL_SECONDS)

        await repo.get_news()
        keys = list(redis_client._storage.keys())
        redis_client.expire_now(keys[0])
        await repo.get_news()

        assert inner.call_count == 2

    async def test_deserialized_article_matches_original(self):
        original = _sample_article()
        inner = _CountingRepository([original], total=1)
        redis_client = FakeRedisClient()
        repo = CachedNewsRepository(inner, redis_client, TTL_SECONDS)

        await repo.get_news()
        articles, total = await repo.get_news()

        assert articles[0].id == original.id
        assert articles[0].headline == original.headline
        assert total == 1


class TestCachedNewsRepositoryFailOpen:
    async def test_falls_back_to_inner_repository_when_redis_get_fails(self):
        inner = _CountingRepository([_sample_article()], total=1)
        repo = CachedNewsRepository(inner, _BrokenRedisClient(), TTL_SECONDS)

        articles, total = await repo.get_news()

        assert inner.call_count == 1
        assert len(articles) == 1

    async def test_does_not_raise_when_redis_set_fails(self):
        inner = _CountingRepository([_sample_article()], total=1)
        repo = CachedNewsRepository(inner, _BrokenRedisClient(), TTL_SECONDS)

        articles, total = await repo.get_news()

        assert len(articles) == 1
