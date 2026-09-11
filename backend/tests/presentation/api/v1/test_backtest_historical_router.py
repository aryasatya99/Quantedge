"""
Integration Tests: Backtest Router -- POST /backtest/run/historical

Fokus HANYA pada endpoint historical-data baru (endpoint raw-array
/backtest/run sudah ada test-nya sendiri -- tidak diubah sama sekali
di milestone ini).
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_backtest_from_historical_data import (
    RunBacktestFromHistoricalDataUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.backtest_dependencies import (
    get_run_backtest_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient


def _bars(symbol: str, n: int) -> list[HistoricalPriceBar]:
    rng = np.random.default_rng(5)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.0), 1.0))
    return [
        HistoricalPriceBar(
            symbol=symbol,
            date=date(2026, 1, 1) + timedelta(days=i),
            interval=PriceInterval.DAILY,
            open=Decimal(str(p)),
            high=Decimal(str(p)),
            low=Decimal(str(p)),
            close=Decimal(str(p)),
            adjusted_close=Decimal(str(p)),
            volume=1000,
        )
        for i, p in enumerate(prices)
    ]


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(provider):
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    app.dependency_overrides[get_run_backtest_from_historical_data_use_case] = (
        lambda: RunBacktestFromHistoricalDataUseCase(historical_use_case)
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestRunBacktestHistoricalEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 100))

        response = client.post(
            "/api/v1/backtest/run/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-06-01",
                "short_window": 5,
                "long_window": 15,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert "equity_curve" in body["result"]

    def test_no_authentication_required(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 100))

        response = client.post(
            "/api/v1/backtest/run/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-06-01",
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
            "/api/v1/backtest/run/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-06-01",
                "short_window": 5,
                "long_window": 15,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None
        assert body["reason"] is not None

    def test_short_window_not_less_than_long_window_returns_400(self, client):
        response = client.post(
            "/api/v1/backtest/run/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-06-01",
                "short_window": 20,
                "long_window": 20,
            },
        )

        assert response.status_code == 400

    def test_malformed_payload_returns_422(self, client):
        response = client.post(
            "/api/v1/backtest/run/historical",
            json={"symbol": "AAPL"},
        )

        assert response.status_code == 422

    def test_existing_raw_array_backtest_endpoint_still_works_unchanged(self, client):
        rng = np.random.default_rng(6)
        prices = [100.0]
        for _ in range(99):
            prices.append(max(prices[-1] + rng.normal(0.1, 1.0), 1.0))

        response = client.post(
            "/api/v1/backtest/run",
            json={"prices": prices, "short_window": 5, "long_window": 20},
        )

        assert response.status_code == 200
