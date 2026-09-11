"""
Integration Tests: ML Router -- POST /ml/return-prediction/historical

Fokus HANYA pada endpoint historical-data baru (endpoint raw-array
/ml/return-prediction sudah ada test-nya sendiri -- tidak diubah sama
sekali di milestone ini).
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.predict_return_from_historical_data import (
    PredictReturnFromHistoricalDataUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.ml_dependencies import (
    get_predict_return_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient


def _bars(symbol: str, n: int) -> list[HistoricalPriceBar]:
    rng = np.random.default_rng(3)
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
    app.dependency_overrides[get_predict_return_from_historical_data_use_case] = (
        lambda: PredictReturnFromHistoricalDataUseCase(historical_use_case)
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestPredictReturnHistoricalEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 120))

        response = client.post(
            "/api/v1/ml/return-prediction/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-06-01",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert "mse" in body["result"]
        assert body["result"]["feature_names"] == [
            "return_1d",
            "log_return_1d",
            "momentum_5d",
            "momentum_10d",
            "sma_10_ratio",
            "sma_20_ratio",
            "sma_50_ratio",
            "volatility_10d",
            "rsi_14",
        ]

    def test_no_authentication_required(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 120))

        response = client.post(
            "/api/v1/ml/return-prediction/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-06-01"},
        )

        assert response.status_code == 200

    def test_returns_unavailable_status_not_error_when_provider_unavailable(
        self, client, provider
    ):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/ml/return-prediction/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-06-01"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None
        assert body["reason"] is not None

    def test_insufficient_observations_returns_unavailable(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 30))

        response = client.post(
            "/api/v1/ml/return-prediction/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-02-01"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["observations_used"] == 30

    def test_malformed_payload_returns_422(self, client):
        response = client.post(
            "/api/v1/ml/return-prediction/historical",
            json={"symbol": "AAPL"},
        )

        assert response.status_code == 422

    def test_existing_raw_array_return_prediction_endpoint_still_works_unchanged(self, client):
        rng = np.random.default_rng(2)
        features = [[float(rng.normal()), float(rng.normal())] for _ in range(60)]
        target_returns = [float(rng.normal(0, 0.01)) for _ in range(60)]

        response = client.post(
            "/api/v1/ml/return-prediction",
            json={"features": features, "target_returns": target_returns},
        )

        assert response.status_code == 200
