"""
Integration Tests: ML Router --
POST /ml/return-prediction/walk-forward/historical
POST /ml/return-prediction/compare/historical

Fokus HANYA pada dua endpoint historical-data baru (endpoint raw-array
/ml/return-prediction/walk-forward & /ml/return-prediction/compare
sudah ada test-nya sendiri -- tidak diubah sama sekali di milestone
ini).
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.compare_ml_strategy_to_baseline_from_historical_data import (
    CompareMlStrategyToBaselineFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.resolve_historical_ml_features import (
    ResolveHistoricalMlFeaturesUseCase,
)
from app.application.use_cases.run_return_prediction_walk_forward_backtest_from_historical_data import (
    RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.ml_dependencies import (
    get_compare_ml_strategy_to_baseline_from_historical_data_use_case,
    get_run_return_prediction_walk_forward_backtest_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient


def _bars(symbol: str, n: int) -> list[HistoricalPriceBar]:
    rng = np.random.default_rng(8)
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
    resolver = ResolveHistoricalMlFeaturesUseCase(historical_use_case)
    app.dependency_overrides[
        get_run_return_prediction_walk_forward_backtest_from_historical_data_use_case
    ] = lambda: RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase(resolver)
    app.dependency_overrides[get_compare_ml_strategy_to_baseline_from_historical_data_use_case] = (
        lambda: CompareMlStrategyToBaselineFromHistoricalDataUseCase(resolver)
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestWalkForwardHistoricalEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 150))

        response = client.post(
            "/api/v1/ml/return-prediction/walk-forward/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-06-01",
                "training_window": 40,
                "retrain_every": 10,
                "min_training_observations": 10,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert body["result"]["num_predictions"] > 0

    def test_no_authentication_required(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 150))

        response = client.post(
            "/api/v1/ml/return-prediction/walk-forward/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-06-01",
                "training_window": 40,
                "retrain_every": 10,
                "min_training_observations": 10,
            },
        )

        assert response.status_code == 200

    def test_returns_unavailable_when_provider_unavailable(self, client, provider):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/ml/return-prediction/walk-forward/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-06-01"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None

    def test_malformed_payload_returns_422(self, client):
        response = client.post(
            "/api/v1/ml/return-prediction/walk-forward/historical",
            json={"symbol": "AAPL"},
        )

        assert response.status_code == 422

    def test_existing_raw_array_walk_forward_endpoint_still_works_unchanged(self, client):
        rng = np.random.default_rng(4)
        n = 60
        features = [[float(rng.normal()), float(rng.normal())] for _ in range(n)]
        prices = [100.0]
        for _ in range(n - 1):
            prices.append(max(prices[-1] + rng.normal(0.1, 1.0), 1.0))

        response = client.post(
            "/api/v1/ml/return-prediction/walk-forward",
            json={
                "features": features,
                "prices": prices,
                "training_window": 20,
                "retrain_every": 5,
                "min_training_observations": 10,
            },
        )

        assert response.status_code == 200


class TestCompareHistoricalEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 150))

        response = client.post(
            "/api/v1/ml/return-prediction/compare/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-06-01",
                "training_window": 40,
                "retrain_every": 10,
                "min_training_observations": 10,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert "ml_outperformed" in body["result"]

    def test_returns_unavailable_when_provider_unavailable(self, client, provider):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/ml/return-prediction/compare/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-06-01"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None

    def test_malformed_payload_returns_422(self, client):
        response = client.post(
            "/api/v1/ml/return-prediction/compare/historical",
            json={"symbol": "AAPL"},
        )

        assert response.status_code == 422

    def test_existing_raw_array_compare_endpoint_still_works_unchanged(self, client):
        rng = np.random.default_rng(4)
        n = 60
        features = [[float(rng.normal()), float(rng.normal())] for _ in range(n)]
        prices = [100.0]
        for _ in range(n - 1):
            prices.append(max(prices[-1] + rng.normal(0.1, 1.0), 1.0))

        response = client.post(
            "/api/v1/ml/return-prediction/compare",
            json={
                "features": features,
                "prices": prices,
                "training_window": 20,
                "retrain_every": 5,
                "min_training_observations": 10,
            },
        )

        assert response.status_code == 200
