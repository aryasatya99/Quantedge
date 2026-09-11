"""
Integration Tests: ML Router -- POST /ml/return-prediction/walk-forward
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


class TestReturnPredictionWalkForwardEndpoint:
    def test_valid_request_returns_full_result(self, client):
        response = client.post(
            "/api/v1/ml/return-prediction/walk-forward", json=_synthetic_payload()
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "training_window",
            "prediction_horizon",
            "retrain_every",
            "window_mode",
            "threshold",
            "num_predictions",
            "num_evaluable_predictions",
            "predicted_returns",
            "actual_returns",
            "prediction_indices",
            "ml_mse",
            "ml_rmse",
            "ml_mae",
            "ml_r_squared",
            "total_return",
            "annualized_return",
            "annualized_volatility",
            "sharpe_ratio",
            "max_drawdown",
            "num_trades",
            "win_rate",
            "equity_curve",
            "trades",
            "trade_stats",
        }
        assert len(body["equity_curve"]) == 40
        assert body["trades"] is None
        assert body["trade_stats"] is None

    def test_include_trades_true_exposes_trades(self, client):
        payload = {**_synthetic_payload(), "include_trades": True}

        response = client.post("/api/v1/ml/return-prediction/walk-forward", json=payload)

        assert response.status_code == 200
        body = response.json()
        assert body["trade_stats"] is not None

    def test_training_window_larger_than_data_rejected(self, client):
        payload = _synthetic_payload()
        payload["training_window"] = 5000
        payload["min_training_observations"] = 10

        response = client.post("/api/v1/ml/return-prediction/walk-forward", json=payload)

        assert response.status_code == 422

    def test_mismatched_features_prices_length_rejected(self, client):
        payload = _synthetic_payload()
        payload["features"] = payload["features"][:-1]

        response = client.post("/api/v1/ml/return-prediction/walk-forward", json=payload)

        assert response.status_code == 422

    def test_invalid_window_mode_rejected_at_schema_layer(self, client):
        payload = {**_synthetic_payload(), "window_mode": "not_a_real_mode"}

        response = client.post("/api/v1/ml/return-prediction/walk-forward", json=payload)

        assert response.status_code == 422

    def test_nan_rejected_at_schema_layer(self, client):
        payload = _synthetic_payload()
        payload["prices"][0] = float("nan")

        response = _post_raw_json(client, "/api/v1/ml/return-prediction/walk-forward", payload)

        assert response.status_code == 422

    def test_no_authentication_required(self, client):
        response = client.post(
            "/api/v1/ml/return-prediction/walk-forward", json=_synthetic_payload()
        )

        assert response.status_code == 200


class TestReturnPredictionWalkForwardRateLimit:
    def test_endpoint_is_rate_limited(self, client):
        from app.core.config import get_settings

        settings = get_settings()
        payload = _synthetic_payload()

        max_attempts = settings.RATE_LIMIT_ML_WALK_FORWARD_MAX_ATTEMPTS
        last_response = None
        for _ in range(max_attempts + 1):
            last_response = client.post(
                "/api/v1/ml/return-prediction/walk-forward", json=payload
            )

        assert last_response.status_code == 429
        assert "Retry-After" in last_response.headers
