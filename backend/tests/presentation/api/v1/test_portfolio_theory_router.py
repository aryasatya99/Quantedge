"""
Integration Tests: Portfolio Theory Router -- POST /portfolio-theory/capm/historical

Fokus HANYA pada endpoint historical-data baru (endpoint raw-array
/capm sudah ada sebelumnya tanpa test router khusus -- tidak diubah
sama sekali di task ini, jadi tidak perlu test baru untuk itu).
"""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.analyze_capm_from_historical_data import (
    AnalyzeCapmFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.portfolio_theory_dependencies import (
    get_analyze_capm_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient


def _bar(symbol: str, day: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=date(2026, 1, day),
        interval=PriceInterval.DAILY,
        open=Decimal(str(close)),
        high=Decimal(str(close)),
        low=Decimal(str(close)),
        close=Decimal(str(close)),
        adjusted_close=Decimal(str(close)),
        volume=1000,
    )


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(provider):
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    app.dependency_overrides[get_analyze_capm_from_historical_data_use_case] = (
        lambda: AnalyzeCapmFromHistoricalDataUseCase(GetReturnSeriesUseCase(historical_use_case))
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestCapmHistoricalEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        asset_prices = [100, 101, 103, 102, 105, 107, 106, 108, 110, 109]
        market_prices = [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8]
        provider.set_bars("AAPL", [_bar("AAPL", i + 1, p) for i, p in enumerate(asset_prices)])
        provider.set_bars("SPY", [_bar("SPY", i + 1, p) for i, p in enumerate(market_prices)])

        response = client.post(
            "/api/v1/portfolio-theory/capm/historical",
            json={
                "asset_symbol": "AAPL",
                "market_symbol": "SPY",
                "start_date": "2026-01-01",
                "end_date": "2026-01-10",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert "beta" in body["result"]

    def test_no_authentication_required(self, client, provider):
        provider.set_bars("AAPL", [_bar("AAPL", 1, 100)])
        provider.set_bars("SPY", [_bar("SPY", 1, 50)])

        response = client.post(
            "/api/v1/portfolio-theory/capm/historical",
            json={
                "asset_symbol": "AAPL",
                "market_symbol": "SPY",
                "start_date": "2026-01-01",
                "end_date": "2026-01-01",
            },
        )

        assert response.status_code == 200

    def test_returns_unavailable_status_not_error_when_provider_unavailable(
        self, client, provider
    ):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/portfolio-theory/capm/historical",
            json={
                "asset_symbol": "AAPL",
                "market_symbol": "SPY",
                "start_date": "2026-01-01",
                "end_date": "2026-01-10",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None
        assert body["reason"] is not None

    def test_invalid_date_range_via_query_returns_unavailable(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/capm/historical",
            json={
                "asset_symbol": "AAPL",
                "market_symbol": "SPY",
                "start_date": "2026-01-10",
                "end_date": "2026-01-01",
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_malformed_payload_returns_422(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/capm/historical",
            json={"asset_symbol": "AAPL"},
        )

        assert response.status_code == 422

    def test_oversized_symbol_returns_422(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/capm/historical",
            json={
                "asset_symbol": "A" * 50,
                "market_symbol": "SPY",
                "start_date": "2026-01-01",
                "end_date": "2026-01-10",
            },
        )

        assert response.status_code == 422

    def test_existing_raw_array_capm_endpoint_still_works_unchanged(self, client):
        """Membuktikan kontrak lama (raw asset_returns/market_returns) tidak berubah sama sekali."""
        response = client.post(
            "/api/v1/portfolio-theory/capm",
            json={
                "asset_returns": [0.01, 0.02, -0.01, 0.03, -0.02],
                "market_returns": [0.008, 0.018, -0.008, 0.025, -0.015],
                "risk_free_rate": 0.02,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {"beta", "expected_return", "alpha"}
