"""
Unit/Integration Tests: GetHistoricalMarketDataUseCase request coalescing

Covers the concurrency-audit finding fixed here: N concurrent requests
for the IDENTICAL (symbol, start_date, end_date, interval) key that all
observe an empty cache must coalesce into exactly ONE upstream provider
call, while requests for DIFFERENT keys must never block each other.

Uses the REAL MassiveHistoricalMarketDataProvider with a mocked HTTP
transport (httpx.MockTransport, async handler) rather than the simple
in-memory FakeHistoricalMarketDataProvider -- the previous concurrency
audit found that in-memory fakes with no genuine I/O never actually
interleave under asyncio.gather, which would hide this exact race. NO
real Massive API call is made anywhere in this file.
"""

import asyncio
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import httpx
import pytest

from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.exceptions.domain_exceptions import HistoricalMarketDataProviderError
from app.domain.value_objects.stock_symbol import StockSymbol
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

BASE_URL = "https://api.massive.com"
_ORIGINAL_ASYNC_CLIENT_INIT = httpx.AsyncClient.__init__


def _mock_aggs_response(num_bars: int, base_date: date) -> dict:
    results = []
    for i in range(num_bars):
        day = base_date + timedelta(days=i)
        ts_ms = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp() * 1000)
        price = 100.0 + i
        results.append(
            {"t": ts_ms, "o": price - 0.1, "h": price + 0.2, "l": price - 0.2, "c": price, "v": 1_000_000}
        )
    return {"status": "OK", "results": results}


def _patch_httpx(monkeypatch, handler) -> None:
    """
    Always rebuilds from the TRUE original AsyncClient.__init__ (captured
    once at import time), never from whatever is currently on the class --
    re-patching mid-test (see TestUpstreamFailureIsShared/TestNoStaleInFlightEntries,
    which swap the handler partway through) would otherwise stack on top
    of the previous patch instead of replacing it.
    """

    def patched_init(self, *args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        _ORIGINAL_ASYNC_CLIENT_INIT(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)


def _make_use_case() -> GetHistoricalMarketDataUseCase:
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)
    repository = FakeHistoricalPriceRepository()
    return GetHistoricalMarketDataUseCase(repository, provider), repository


@pytest.fixture(autouse=True)
def _clean_in_flight_registry():
    """
    _in_flight is a ClassVar shared process-wide -- guard against any test
    leaving a stale entry (would only happen on a genuine bug) silently
    contaminating a later test. Each test also uses a distinct symbol/date
    range so keys never collide across tests even without this fixture.
    """
    yield
    assert GetHistoricalMarketDataUseCase._in_flight == {}


class TestIdenticalConcurrentRequestsCoalesce:
    """Test 1: identical concurrent cache-miss requests -> exactly 1 upstream call."""

    async def test_five_concurrent_identical_requests_produce_one_upstream_call(self, monkeypatch):
        call_count = 0
        base_date = date(2026, 1, 1)

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.01)  # forces genuine interleaving, not a timing guess
            return httpx.Response(200, json=_mock_aggs_response(50, base_date))

        _patch_httpx(monkeypatch, handler)
        use_case, repository = _make_use_case()
        request = GetHistoricalPricesInput(
            symbol="COAL1", start_date=base_date, end_date=base_date + timedelta(days=49)
        )

        results = await asyncio.gather(*[use_case.execute(request) for _ in range(5)])

        assert call_count == 1
        assert all(len(r.bars) == 50 for r in results)
        first = [b.__dict__ for b in results[0].bars]
        for other in results[1:]:
            assert [b.__dict__ for b in other.bars] == first

        cached = await repository.find_by_symbol_and_range(
            "COAL1", base_date, base_date + timedelta(days=49), PriceInterval.DAILY
        )
        assert len(cached) == 50


class TestWarmCacheProducesZeroUpstreamCalls:
    """Test 2."""

    async def test_warm_cache_after_coalesced_fetch_makes_no_further_calls(self, monkeypatch):
        call_count = 0
        base_date = date(2026, 2, 1)

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.01)
            return httpx.Response(200, json=_mock_aggs_response(30, base_date))

        _patch_httpx(monkeypatch, handler)
        use_case, _ = _make_use_case()
        request = GetHistoricalPricesInput(
            symbol="COAL2", start_date=base_date, end_date=base_date + timedelta(days=29)
        )

        await asyncio.gather(*[use_case.execute(request) for _ in range(5)])
        assert call_count == 1

        results = await asyncio.gather(*[use_case.execute(request) for _ in range(6)])

        assert call_count == 1  # no additional upstream calls -- cache is warm
        assert all(len(r.bars) == 30 for r in results)


class TestDifferentKeysDoNotCoalesce:
    """Test 3: distinct symbol/date-range keys get independent upstream calls, run concurrently."""

    async def test_three_distinct_keys_each_produce_their_own_upstream_call(self, monkeypatch):
        call_log: list[str] = []
        base_date = date(2026, 3, 1)
        other_base_date = date(2025, 3, 1)

        async def handler(request: httpx.Request) -> httpx.Response:
            call_log.append(str(request.url))
            await asyncio.sleep(0.01)
            return httpx.Response(200, json=_mock_aggs_response(20, base_date))

        _patch_httpx(monkeypatch, handler)
        use_case, _ = _make_use_case()

        request_aapl_range_a = GetHistoricalPricesInput(
            symbol="COAL3A", start_date=base_date, end_date=base_date + timedelta(days=19)
        )
        request_aapl_range_b = GetHistoricalPricesInput(
            symbol="COAL3A", start_date=other_base_date, end_date=other_base_date + timedelta(days=19)
        )
        request_msft_range_a = GetHistoricalPricesInput(
            symbol="COAL3B", start_date=base_date, end_date=base_date + timedelta(days=19)
        )

        await asyncio.gather(
            use_case.execute(request_aapl_range_a),
            use_case.execute(request_aapl_range_b),
            use_case.execute(request_msft_range_a),
        )

        assert len(call_log) == 3
        # Distinct URLs prove distinct requests were actually made (not
        # accidentally coalesced across different symbols/ranges).
        assert len(set(call_log)) == 3


class TestUpstreamFailureIsShared:
    """Test 4."""

    async def test_shared_failure_then_successful_retry(self, monkeypatch):
        call_count = 0
        base_date = date(2026, 4, 1)

        async def failing_handler(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.01)
            return httpx.Response(500, json={"status": "ERROR", "error": "simulated upstream failure"})

        _patch_httpx(monkeypatch, failing_handler)
        use_case, _ = _make_use_case()
        request = GetHistoricalPricesInput(
            symbol="COAL4", start_date=base_date, end_date=base_date + timedelta(days=19)
        )

        results = await asyncio.gather(
            *[use_case.execute(request) for _ in range(5)], return_exceptions=True
        )

        assert call_count == 1
        assert len(results) == 5
        assert all(isinstance(r, HistoricalMarketDataProviderError) for r in results)
        # In-flight entry must have been cleaned up despite failure.
        assert GetHistoricalMarketDataUseCase._in_flight == {}

        async def succeeding_handler(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.01)
            return httpx.Response(200, json=_mock_aggs_response(20, base_date))

        _patch_httpx(monkeypatch, succeeding_handler)

        retry_result = await use_case.execute(request)

        assert call_count == 2
        assert len(retry_result.bars) == 20


class TestCancellationOfOneWaiter:
    """Test 5."""

    async def test_cancelling_one_waiter_does_not_cancel_the_shared_fetch(self, monkeypatch):
        call_count = 0
        release_response = asyncio.Event()
        base_date = date(2026, 5, 1)

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            await release_response.wait()
            return httpx.Response(200, json=_mock_aggs_response(15, base_date))

        _patch_httpx(monkeypatch, handler)
        use_case, repository = _make_use_case()
        request = GetHistoricalPricesInput(
            symbol="COAL5", start_date=base_date, end_date=base_date + timedelta(days=14)
        )

        tasks = [asyncio.ensure_future(use_case.execute(request)) for _ in range(4)]
        # Let all 4 tasks actually start and reach the shared in-flight fetch.
        await asyncio.sleep(0)
        await asyncio.sleep(0)

        cancelled_task = tasks[0]
        cancelled_task.cancel()

        with pytest.raises(asyncio.CancelledError):
            await cancelled_task

        release_response.set()
        remaining_results = await asyncio.gather(*tasks[1:])

        assert call_count == 1  # the shared upstream fetch was never cancelled/re-triggered
        assert all(len(r.bars) == 15 for r in remaining_results)

        cached = await repository.find_by_symbol_and_range(
            "COAL5", base_date, base_date + timedelta(days=14), PriceInterval.DAILY
        )
        assert len(cached) == 15


class TestNoDuplicatePersistence:
    """Test 6."""

    async def test_five_concurrent_callers_persist_exactly_once(self, monkeypatch):
        upsert_call_count = 0
        base_date = date(2026, 6, 1)

        async def handler(request: httpx.Request) -> httpx.Response:
            await asyncio.sleep(0.01)
            return httpx.Response(200, json=_mock_aggs_response(10, base_date))

        _patch_httpx(monkeypatch, handler)
        provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)
        repository = FakeHistoricalPriceRepository()

        original_upsert = repository.upsert_bars

        async def counting_upsert(bars):
            nonlocal upsert_call_count
            upsert_call_count += 1
            await original_upsert(bars)

        repository.upsert_bars = counting_upsert

        use_case = GetHistoricalMarketDataUseCase(repository, provider)
        request = GetHistoricalPricesInput(
            symbol="COAL6", start_date=base_date, end_date=base_date + timedelta(days=9)
        )

        await asyncio.gather(*[use_case.execute(request) for _ in range(5)])

        assert upsert_call_count == 1


class TestNoStaleInFlightEntries:
    """Test 7."""

    async def test_registry_empty_after_success_and_after_failure_then_retry_works(self, monkeypatch):
        base_date = date(2026, 7, 1)

        async def succeeding_handler(request: httpx.Request) -> httpx.Response:
            await asyncio.sleep(0.01)
            return httpx.Response(200, json=_mock_aggs_response(12, base_date))

        _patch_httpx(monkeypatch, succeeding_handler)
        use_case, _ = _make_use_case()
        success_request = GetHistoricalPricesInput(
            symbol="COAL7A", start_date=base_date, end_date=base_date + timedelta(days=11)
        )

        await asyncio.gather(*[use_case.execute(success_request) for _ in range(3)])
        assert GetHistoricalMarketDataUseCase._in_flight == {}

        async def failing_handler(request: httpx.Request) -> httpx.Response:
            await asyncio.sleep(0.01)
            return httpx.Response(503, json={"status": "ERROR"})

        _patch_httpx(monkeypatch, failing_handler)
        failing_request = GetHistoricalPricesInput(
            symbol="COAL7B", start_date=base_date, end_date=base_date + timedelta(days=11)
        )

        results = await asyncio.gather(
            *[use_case.execute(failing_request) for _ in range(3)], return_exceptions=True
        )
        assert all(isinstance(r, HistoricalMarketDataProviderError) for r in results)
        assert GetHistoricalMarketDataUseCase._in_flight == {}

        # A later request for the SAME previously-failed key must execute normally.
        _patch_httpx(monkeypatch, succeeding_handler)
        retry_result = await use_case.execute(failing_request)
        assert len(retry_result.bars) == 12
        assert GetHistoricalMarketDataUseCase._in_flight == {}


class TestDoubleCheckedCacheInsideCoalescedFetch:
    """
    Critical requirement: the coalesced fetch must re-check the cache
    AFTER winning the in-flight registration race, not just rely on the
    per-caller pre-check -- covers the case where the cache was
    populated by an unrelated write that landed between the initial
    per-caller cache miss and the shared Task actually starting to run.
    """

    async def test_fetch_and_persist_returns_cached_bars_without_calling_provider(self, monkeypatch):
        call_count = 0
        base_date = date(2026, 8, 1)

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            return httpx.Response(200, json=_mock_aggs_response(5, base_date))

        _patch_httpx(monkeypatch, handler)
        use_case, repository = _make_use_case()
        symbol = StockSymbol("COAL8")
        start_date = base_date
        end_date = base_date + timedelta(days=4)

        # Simulates the cache having been populated by someone else
        # between the caller's own first check and this internal fetch.
        pre_existing_bars = [
            HistoricalPriceBar(
                symbol="COAL8",
                date=start_date + timedelta(days=i),
                interval=PriceInterval.DAILY,
                open=Decimal("50"),
                high=Decimal("50"),
                low=Decimal("50"),
                close=Decimal("50"),
                adjusted_close=Decimal("50"),
                volume=1,
            )
            for i in range(3)
        ]
        await repository.upsert_bars(pre_existing_bars)

        bars = await use_case._fetch_and_persist(symbol, start_date, end_date, PriceInterval.DAILY)

        assert call_count == 0  # provider never called -- double-check found cached data
        assert len(bars) == 3
        assert all(b.close == Decimal("50") for b in bars)
