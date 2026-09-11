"""
Integration Tests: ML Router --
POST /ml/return-prediction/model-comparison(/historical)

Milestone 13 -- membandingkan BEBERAPA algoritma regresi return
(xgboost vs random_forest) pada data/split identik. BEDA dari
POST /ml/return-prediction/compare (strategy backtest P&L comparison,
tidak diubah/diduplikasi di sini -- lihat test_ml_strategy_comparison_router.py).
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.compare_return_prediction_models_from_historical_data import (
    CompareReturnPredictionModelsFromHistoricalDataUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.ml_dependencies import (
    get_compare_return_prediction_models_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient


def _synthetic_payload(n=30, num_features=2, seed=1):
    rng = np.random.default_rng(seed)
    X = rng.normal(0, 1, (n, num_features))
    y = 0.001 + 0.5 * X[:, 0] - 0.3 * X[:, 1] + rng.normal(0, 0.0005, n)
    return {
        "features": X.tolist(),
        "target_returns": y.tolist(),
        "test_size_ratio": 0.2,
    }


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
    app.dependency_overrides[get_compare_return_prediction_models_from_historical_data_use_case] = (
        lambda: CompareReturnPredictionModelsFromHistoricalDataUseCase(historical_use_case)
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestModelComparisonRawEndpoint:
    def test_default_model_types_compares_xgboost_and_random_forest(self, client):
        response = client.post(
            "/api/v1/ml/return-prediction/model-comparison", json=_synthetic_payload()
        )

        assert response.status_code == 200
        body = response.json()
        assert len(body["results"]) == 2
        assert {r["model_type"] for r in body["results"]} == {"xgboost", "random_forest"}

    def test_results_share_identical_test_set(self, client):
        """Both models must be evaluated on the exact same chronological test rows."""
        response = client.post(
            "/api/v1/ml/return-prediction/model-comparison", json=_synthetic_payload()
        )

        body = response.json()
        actuals = [tuple(r["actual_returns"]) for r in body["results"]]
        assert actuals[0] == actuals[1]

    def test_explicit_single_model_type(self, client):
        payload = {**_synthetic_payload(), "model_types": ["random_forest"]}

        response = client.post("/api/v1/ml/return-prediction/model-comparison", json=payload)

        assert response.status_code == 200
        body = response.json()
        assert len(body["results"]) == 1
        assert body["results"][0]["model_type"] == "random_forest"

    def test_unknown_model_type_rejected_at_schema_layer(self, client):
        payload = {**_synthetic_payload(), "model_types": ["lstm"]}

        response = client.post("/api/v1/ml/return-prediction/model-comparison", json=payload)

        assert response.status_code == 422

    def test_too_few_observations_rejected_at_schema_layer(self, client):
        payload = _synthetic_payload(n=5)

        response = client.post("/api/v1/ml/return-prediction/model-comparison", json=payload)

        assert response.status_code == 422

    def test_no_authentication_required(self, client):
        response = client.post(
            "/api/v1/ml/return-prediction/model-comparison", json=_synthetic_payload()
        )

        assert response.status_code == 200


class TestModelComparisonHistoricalEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 120))

        response = client.post(
            "/api/v1/ml/return-prediction/model-comparison/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-06-01"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert len(body["result"]["results"]) == 2

    def test_returns_unavailable_status_not_error_when_provider_unavailable(
        self, client, provider
    ):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/ml/return-prediction/model-comparison/historical",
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
            "/api/v1/ml/return-prediction/model-comparison/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-02-01"},
        )

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_malformed_payload_returns_422(self, client):
        response = client.post(
            "/api/v1/ml/return-prediction/model-comparison/historical",
            json={"symbol": "AAPL"},
        )

        assert response.status_code == 422

    def test_no_authentication_required(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 120))

        response = client.post(
            "/api/v1/ml/return-prediction/model-comparison/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-06-01"},
        )

        assert response.status_code == 200
