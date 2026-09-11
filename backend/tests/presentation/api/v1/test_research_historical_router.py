"""
Integration Tests: Research Router -- POST /research/analyze/historical

Fokus HANYA pada endpoint historical-data baru (endpoint raw-array
/research/analyze sudah ada test-nya sendiri di
test_research_router.py -- tidak diubah sama sekali di milestone ini).
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.generate_research_analysis_from_historical_data import (
    GenerateResearchAnalysisFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.research_dependencies import (
    get_generate_research_analysis_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient


def _bar(symbol: str, offset_days: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=date(2026, 1, 1) + timedelta(days=offset_days),
        interval=PriceInterval.DAILY,
        open=Decimal(str(close)),
        high=Decimal(str(close)),
        low=Decimal(str(close)),
        close=Decimal(str(close)),
        adjusted_close=Decimal(str(close)),
        volume=1000,
    )


def _bars(symbol: str, n: int) -> list[HistoricalPriceBar]:
    prices = [100.0 + (i % 7) - 3 + i * 0.1 for i in range(n)]
    return [_bar(symbol, i, p) for i, p in enumerate(prices)]


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(provider):
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    app.dependency_overrides[get_generate_research_analysis_from_historical_data_use_case] = (
        lambda: GenerateResearchAnalysisFromHistoricalDataUseCase(historical_use_case)
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestResearchAnalyzeHistoricalEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90))

        response = client.post(
            "/api/v1/research/analyze/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-04-01",
                "short_window": 5,
                "long_window": 15,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert set(body["result"].keys()) == {
            "backtest",
            "risk",
            "benchmark",
            "factor",
            "ml_comparison",
            "insights",
        }
        assert body["result"]["factor"] is None
        assert body["result"]["ml_comparison"] is None

    def test_no_authentication_required(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90))

        response = client.post(
            "/api/v1/research/analyze/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-04-01",
                "short_window": 5,
                "long_window": 15,
            },
        )

        assert response.status_code == 200

    def test_returns_unavailable_status_not_error_when_provider_unavailable(
        self, client, provider
    ):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/research/analyze/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-04-01",
                "short_window": 5,
                "long_window": 15,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None
        assert body["reason"] is not None

    def test_insufficient_observations_returns_unavailable(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 10))

        response = client.post(
            "/api/v1/research/analyze/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-01-10",
                "short_window": 5,
                "long_window": 15,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["observations_used"] == 10

    def test_short_window_not_less_than_long_window_returns_400(self, client):
        response = client.post(
            "/api/v1/research/analyze/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-04-01",
                "short_window": 20,
                "long_window": 20,
            },
        )

        assert response.status_code == 400

    def test_malformed_payload_returns_422(self, client):
        response = client.post(
            "/api/v1/research/analyze/historical",
            json={"symbol": "AAPL"},
        )

        assert response.status_code == 422

    def test_existing_raw_array_research_endpoint_still_works_unchanged(self, client):
        import numpy as np

        rng = np.random.default_rng(1)
        prices = [100.0]
        for _ in range(99):
            prices.append(max(prices[-1] + rng.normal(0.1, 1.0), 1.0))

        response = client.post(
            "/api/v1/research/analyze",
            json={"prices": prices, "short_window": 5, "long_window": 20},
        )

        assert response.status_code == 200


class TestBenchmarkSection:
    def test_benchmark_populated_when_symbol_supplied(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90))
        provider.set_bars("SPY", _bars("SPY", 90))

        response = client.post(
            "/api/v1/research/analyze/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-04-01",
                "short_window": 5,
                "long_window": 15,
                "benchmark_symbol": "SPY",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"]["benchmark"] is not None
        assert body["benchmark_reason"] is None

    def test_benchmark_reason_populated_but_request_stays_available(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90))
        provider.mark_unavailable("SPY")

        response = client.post(
            "/api/v1/research/analyze/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-04-01",
                "short_window": 5,
                "long_window": 15,
                "benchmark_symbol": "SPY",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"]["benchmark"] is None
        assert body["benchmark_reason"] is not None

    def test_benchmark_omitted_by_default(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90))

        response = client.post(
            "/api/v1/research/analyze/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-04-01",
                "short_window": 5,
                "long_window": 15,
            },
        )

        body = response.json()
        assert body["result"]["benchmark"] is None
        assert body["benchmark_reason"] is None
