"""
Integration Tests: ML Router -- POST /ml/return-prediction

Endpoint ini SENGAJA tidak memerlukan JWT -- pola yang sama dengan
POST /ml/predict-direction/POST /backtest/run: stateless, tidak
menyimpan/mengakses data user manapun, hanya menerima array fitur +
target return dan mengembalikan hasil komputasi murni.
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


def _synthetic_payload(n=30, num_features=2, seed=1):
    rng = np.random.default_rng(seed)
    X = rng.normal(0, 1, (n, num_features))
    y = 0.001 + 0.5 * X[:, 0] - 0.3 * X[:, 1] + rng.normal(0, 0.0005, n)
    return {
        "features": X.tolist(),
        "target_returns": y.tolist(),
        "test_size_ratio": 0.2,
    }


@pytest.fixture
def client():
    redis_client = FakeRedisClient()
    app.dependency_overrides[get_redis_client] = lambda: redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestReturnPredictionEndpoint:
    def test_valid_request_returns_full_result(self, client):
        response = client.post("/api/v1/ml/return-prediction", json=_synthetic_payload())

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
        assert len(body["predictions"]) == body["test_size"]
        assert len(body["actual_returns"]) == body["test_size"]
        assert body["model_type"] == "xgboost"
        assert body["best_hyperparameters"] is None

    def test_random_forest_model_type_returns_feature_importance(self, client):
        payload = {**_synthetic_payload(), "model_type": "random_forest"}

        response = client.post("/api/v1/ml/return-prediction", json=payload)

        assert response.status_code == 200
        body = response.json()
        assert body["model_type"] == "random_forest"
        assert body["feature_importance"] is not None

    def test_unknown_model_type_rejected_at_schema_layer(self, client):
        payload = {**_synthetic_payload(), "model_type": "lstm"}

        response = client.post("/api/v1/ml/return-prediction", json=payload)

        assert response.status_code == 422

    def test_tune_hyperparameters_returns_best_hyperparameters(self, client):
        payload = {**_synthetic_payload(n=40), "tune_hyperparameters": True}

        response = client.post("/api/v1/ml/return-prediction", json=payload)

        assert response.status_code == 200
        assert response.json()["best_hyperparameters"] is not None

    def test_feature_names_echoed_when_supplied(self, client):
        payload = {**_synthetic_payload(), "feature_names": ["momentum", "volatility"]}

        response = client.post("/api/v1/ml/return-prediction", json=payload)

        assert response.status_code == 200
        assert response.json()["feature_names"] == ["momentum", "volatility"]

    def test_feature_names_null_when_omitted(self, client):
        response = client.post("/api/v1/ml/return-prediction", json=_synthetic_payload())

        assert response.status_code == 200
        assert response.json()["feature_names"] is None

    def test_too_few_observations_rejected_at_schema_layer(self, client):
        payload = _synthetic_payload(n=5)

        response = client.post("/api/v1/ml/return-prediction", json=payload)

        assert response.status_code == 422

    def test_mismatched_lengths_rejected(self, client):
        payload = _synthetic_payload()
        payload["target_returns"] = payload["target_returns"][:-1]

        response = client.post("/api/v1/ml/return-prediction", json=payload)

        assert response.status_code == 422

    def test_single_test_row_rejected_with_422(self, client):
        payload = _synthetic_payload(n=10)
        payload["test_size_ratio"] = 0.1

        response = client.post("/api/v1/ml/return-prediction", json=payload)

        assert response.status_code == 422

    def test_nan_rejected_at_schema_layer(self, client):
        payload = _synthetic_payload()
        payload["features"][0][0] = float("nan")

        response = _post_raw_json(client, "/api/v1/ml/return-prediction", payload)

        assert response.status_code == 422

    def test_infinity_rejected_at_schema_layer(self, client):
        payload = _synthetic_payload()
        payload["target_returns"][0] = float("inf")

        response = _post_raw_json(client, "/api/v1/ml/return-prediction", payload)

        assert response.status_code == 422

    def test_excessive_observations_rejected_at_schema_layer(self, client):
        payload = _synthetic_payload(n=6000)

        response = client.post("/api/v1/ml/return-prediction", json=payload)

        assert response.status_code == 422

    def test_no_authentication_required(self, client):
        response = client.post("/api/v1/ml/return-prediction", json=_synthetic_payload())

        assert response.status_code == 200

    def test_existing_predict_direction_endpoint_still_works_unchanged(self, client):
        """Proves this task did not alter the existing classification endpoint's contract."""
        rng = np.random.default_rng(2)
        prices = [100.0]
        for _ in range(149):
            prices.append(max(prices[-1] + rng.normal(0.05, 1.5), 1.0))

        response = client.post(
            "/api/v1/ml/predict-direction",
            json={"prices": prices, "test_size_ratio": 0.2},
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "accuracy",
            "precision",
            "recall",
            "baseline_accuracy",
            "feature_importance",
            "train_size",
            "test_size",
            "latest_prediction",
            "latest_prediction_probability",
        }


class TestReturnPredictionRateLimit:
    def test_endpoint_is_rate_limited(self, client):
        from app.core.config import get_settings

        settings = get_settings()
        payload = _synthetic_payload()

        max_attempts = settings.RATE_LIMIT_ML_TRAIN_MAX_ATTEMPTS
        last_response = None
        for _ in range(max_attempts + 1):
            last_response = client.post("/api/v1/ml/return-prediction", json=payload)

        assert last_response.status_code == 429
        assert "Retry-After" in last_response.headers
