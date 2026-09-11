"""
Integration Tests: ML Router -- POST /ml/return-prediction/compare
"""

import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from tests.fakes.fake_redis_client import FakeRedisClient


def _post_raw_json(client, url: str, payload: dict):
    body = json.dumps(payload, allow_nan=True)
    return client.post(url, content=body, headers={"Content-Type": "application/json"})


def _synthetic_payload(n=40, seed=1):
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.1, 1.0), 1.0))
    features = [[prices[max(0, i - 1)], float(i)] for i in range(n)]
    return {
        "features": features,
        "prices": prices,
        "training_window": 15,
        "retrain_every": 5,
        "min_training_observations": 10,
    }


@pytest.fixture
def client():
    redis_client = FakeRedisClient()
    app.dependency_overrides[get_redis_client] = lambda: redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestCompareEndpoint:
    def test_valid_request_returns_full_result(self, client):
        response = client.post("/api/v1/ml/return-prediction/compare", json=_synthetic_payload())

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "ml_total_return",
            "baseline_total_return",
            "return_difference",
            "ml_annualized_return",
            "baseline_annualized_return",
            "ml_volatility",
            "baseline_volatility",
            "volatility_difference",
            "ml_sharpe_ratio",
            "baseline_sharpe_ratio",
            "sharpe_difference",
            "ml_max_drawdown",
            "baseline_max_drawdown",
            "drawdown_difference",
            "ml_num_trades",
            "baseline_num_trades",
            "ml_win_rate",
            "baseline_win_rate",
            "ml_outperformed",
            "ml_mse",
            "ml_rmse",
            "ml_mae",
            "ml_r_squared",
            "ml_trades",
            "ml_trade_stats",
            "baseline_trades",
            "baseline_trade_stats",
        }

    def test_return_difference_equals_ml_minus_baseline(self, client):
        response = client.post("/api/v1/ml/return-prediction/compare", json=_synthetic_payload())

        body = response.json()
        assert body["return_difference"] == pytest.approx(
            body["ml_total_return"] - body["baseline_total_return"]
        )

    def test_include_trades_true_exposes_trade_stats(self, client):
        payload = {**_synthetic_payload(), "include_trades": True}

        response = client.post("/api/v1/ml/return-prediction/compare", json=payload)

        assert response.status_code == 200
        body = response.json()
        assert body["ml_trade_stats"] is not None
        assert body["baseline_trade_stats"] is not None

    def test_include_trades_false_omits_trade_fields(self, client):
        response = client.post("/api/v1/ml/return-prediction/compare", json=_synthetic_payload())

        assert response.status_code == 200
        body = response.json()
        assert body["ml_trades"] is None
        assert body["baseline_trades"] is None

    def test_training_window_larger_than_data_rejected(self, client):
        payload = _synthetic_payload()
        payload["training_window"] = 5000

        response = client.post("/api/v1/ml/return-prediction/compare", json=payload)

        assert response.status_code == 422

    def test_mismatched_features_prices_length_rejected(self, client):
        payload = _synthetic_payload()
        payload["features"] = payload["features"][:-1]

        response = client.post("/api/v1/ml/return-prediction/compare", json=payload)

        assert response.status_code == 422

    def test_nan_rejected_at_schema_layer(self, client):
        payload = _synthetic_payload()
        payload["prices"][0] = float("nan")

        response = _post_raw_json(client, "/api/v1/ml/return-prediction/compare", payload)

        assert response.status_code == 422

    def test_no_authentication_required(self, client):
        response = client.post("/api/v1/ml/return-prediction/compare", json=_synthetic_payload())

        assert response.status_code == 200

    def test_existing_walk_forward_endpoint_still_works_unchanged(self, client):
        """Proves this task did not alter the existing walk-forward endpoint's contract."""
        response = client.post(
            "/api/v1/ml/return-prediction/walk-forward", json=_synthetic_payload()
        )

        assert response.status_code == 200
        body = response.json()
        assert "predicted_returns" in body

    def test_existing_return_prediction_endpoint_still_works_unchanged(self, client):
        """Proves this task did not alter the existing raw return-prediction endpoint's contract."""
        rng = np.random.default_rng(2)
        n = 30
        X = rng.normal(0, 1, (n, 2))
        y = 0.001 + 0.5 * X[:, 0] - 0.3 * X[:, 1]

        response = client.post(
            "/api/v1/ml/return-prediction",
            json={"features": X.tolist(), "target_returns": y.tolist(), "test_size_ratio": 0.2},
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "predictions",
            "actual_returns",
            "mse",
            "rmse",
            "mae",
            "r_squared",
            "train_size",
            "test_size",
            "feature_names",
            "model_type",
            "feature_importance",
            "best_hyperparameters",
        }


class TestCompareRateLimit:
    def test_endpoint_is_rate_limited(self, client):
        from app.core.config import get_settings

        settings = get_settings()
        payload = _synthetic_payload()

        max_attempts = settings.RATE_LIMIT_ML_WALK_FORWARD_MAX_ATTEMPTS
        last_response = None
        for _ in range(max_attempts + 1):
            last_response = client.post("/api/v1/ml/return-prediction/compare", json=payload)

        assert last_response.status_code == 429
        assert "Retry-After" in last_response.headers
