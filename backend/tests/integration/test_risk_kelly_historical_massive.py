"""
Integration Test: Massive -> HistoricalMarketDataProvider ->
GetHistoricalMarketDataUseCase/GetReturnSeriesUseCase ->
Historical-data-powered Risk Analytics / Kelly Criterion

Proves the new /risk/var/historical, /risk/monte-carlo/historical, and
/kelly/historical use cases actually resolve REAL data through the
existing Massive provider + request-coalescing infrastructure (never a
second/duplicate cache or fetch mechanism), using httpx.MockTransport
for a genuine async I/O boundary -- NOT the simplistic in-memory fakes,
which the earlier concurrency audit found never actually interleave
under asyncio.gather. NO real Massive API call is made.
"""

import asyncio
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from app.application.dto.kelly_dto import CalculateKellyFromHistoricalDataInput
from app.application.dto.risk_analytics_dto import (
    CalculateVarFromHistoricalDataInput,
    RunMonteCarloFromHistoricalDataInput,
)
from app.application.use_cases.calculate_kelly_from_historical_data import (
    CalculateKellyFromHistoricalDataUseCase,
)
from app.application.use_cases.calculate_var_from_historical_data import (
    CalculateVarFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.run_monte_carlo_from_historical_data import (
    RunMonteCarloFromHistoricalDataUseCase,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

BASE_URL = "https://api.massive.com"
_ORIGINAL_ASYNC_CLIENT_INIT = httpx.AsyncClient.__init__
_BASE_DATE = date(2026, 1, 1)


def _mock_aggs_response(num_bars: int) -> dict:
    results = []
    price = 100.0
    for i in range(num_bars):
        price += 0.3 if i % 3 else -0.15
        day = _BASE_DATE + timedelta(days=i)
        ts_ms = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp() * 1000)
        results.append(
            {"t": ts_ms, "o": price - 0.1, "h": price + 0.2, "l": price - 0.2, "c": price, "v": 1_000_000}
        )
    return {"status": "OK", "results": results}


def _patch_httpx(monkeypatch, handler) -> None:
    def patched_init(self, *args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        _ORIGINAL_ASYNC_CLIENT_INIT(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)


def _build_infra():
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)
    return historical_use_case, return_series_use_case


async def test_var_historical_resolves_real_massive_data(monkeypatch):
    call_count = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(200, json=_mock_aggs_response(60))

    _patch_httpx(monkeypatch, handler)
    _, return_series_use_case = _build_infra()
    use_case = CalculateVarFromHistoricalDataUseCase(return_series_use_case)

    result = await use_case.execute(
        CalculateVarFromHistoricalDataInput(
            symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=59)
        )
    )

    assert call_count == 1
    assert result.status == AnalysisAvailability.AVAILABLE
    assert result.observations_used == 59
    assert result.result.historical_var >= 0


async def test_kelly_historical_resolves_real_massive_data(monkeypatch):
    call_count = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(200, json=_mock_aggs_response(60))

    _patch_httpx(monkeypatch, handler)
    _, return_series_use_case = _build_infra()
    use_case = CalculateKellyFromHistoricalDataUseCase(return_series_use_case)

    result = await use_case.execute(
        CalculateKellyFromHistoricalDataInput(
            symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=59)
        )
    )

    assert call_count == 1
    assert result.status == AnalysisAvailability.AVAILABLE
    assert result.result.kelly_fraction >= 0


async def test_monte_carlo_historical_coalesces_dual_internal_fetch_into_one_upstream_call(
    monkeypatch,
):
    """
    Critical coalescing proof (Phase 10-F): the use case internally fires
    GetReturnSeriesUseCase AND GetHistoricalMarketDataUseCase concurrently
    (asyncio.gather) for the IDENTICAL symbol+range -- with a REAL async
    suspension point (httpx against MockTransport), the existing
    request-coalescing singleflight (get_historical_market_data.py) must
    collapse both into exactly ONE real upstream call, not two.
    """
    call_count = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        await asyncio.sleep(0.01)  # forces genuine interleaving
        return httpx.Response(200, json=_mock_aggs_response(60))

    _patch_httpx(monkeypatch, handler)
    historical_use_case, return_series_use_case = _build_infra()
    use_case = RunMonteCarloFromHistoricalDataUseCase(
        return_series_use_case, historical_use_case
    )

    result = await use_case.execute(
        RunMonteCarloFromHistoricalDataInput(
            symbol="AAPL",
            start_date=_BASE_DATE,
            end_date=_BASE_DATE + timedelta(days=59),
            num_simulations=200,
        )
    )

    assert call_count == 1  # coalesced -- not 2
    assert result.status == AnalysisAvailability.AVAILABLE
    assert result.initial_price is not None
    assert result.expected_return is not None
    assert result.volatility is not None
    assert result.result is not None
