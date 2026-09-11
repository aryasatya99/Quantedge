"""
Integration Tests: Portfolio Theory Router -- POST /portfolio-theory/factor-model
"""

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from tests.fakes.fake_redis_client import FakeRedisClient

_ASSET_RETURNS = [0.012, -0.005, 0.020, 0.008, -0.010, 0.015, 0.003, -0.002]
_FACTOR_A = [0.010, -0.004, 0.018, 0.006, -0.008, 0.012, 0.002, -0.001]
_FACTOR_B = [0.002, 0.001, -0.001, 0.003, 0.000, 0.002, -0.001, 0.001]


@pytest.fixture
def client():
    redis_client = FakeRedisClient()
    app.dependency_overrides[get_redis_client] = lambda: redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestFactorModelEndpoint:
    def test_single_factor_returns_full_result(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/factor-model",
            json={"asset_returns": _ASSET_RETURNS, "factor_returns": {"MARKET": _FACTOR_A}},
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "alpha",
            "factor_loadings",
            "residuals",
            "predicted_returns",
            "r_squared",
            "adjusted_r_squared",
        }
        assert set(body["factor_loadings"].keys()) == {"MARKET"}
        assert len(body["residuals"]) == len(_ASSET_RETURNS)

    def test_multi_factor_preserves_factor_names(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/factor-model",
            json={
                "asset_returns": _ASSET_RETURNS,
                "factor_returns": {"MARKET": _FACTOR_A, "CUSTOM_FACTOR": _FACTOR_B},
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body["factor_loadings"].keys()) == {"MARKET", "CUSTOM_FACTOR"}

    def test_mismatched_lengths_returns_400(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/factor-model",
            json={"asset_returns": _ASSET_RETURNS, "factor_returns": {"MARKET": [0.01, 0.02]}},
        )

        assert response.status_code == 400

    def test_rank_deficient_constant_factor_returns_400(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/factor-model",
            json={
                "asset_returns": _ASSET_RETURNS,
                "factor_returns": {"CONSTANT": [0.01] * len(_ASSET_RETURNS)},
            },
        )

        assert response.status_code == 400

    def test_empty_factor_returns_rejected_at_schema_layer(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/factor-model",
            json={"asset_returns": _ASSET_RETURNS, "factor_returns": {}},
        )

        assert response.status_code == 422

    def test_too_few_asset_returns_rejected_at_schema_layer(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/factor-model",
            json={"asset_returns": [0.01], "factor_returns": {"MARKET": [0.01]}},
        )

        assert response.status_code == 422

    def test_nan_rejected_at_schema_layer(self, client):
        import json

        raw_body = json.dumps(
            {
                "asset_returns": _ASSET_RETURNS,
                "factor_returns": {"MARKET": [float("nan")] * len(_ASSET_RETURNS)},
            },
            allow_nan=True,
        ).encode()

        response = client.post(
            "/api/v1/portfolio-theory/factor-model",
            content=raw_body,
            headers={"Content-Type": "application/json"},
        )

        assert response.status_code == 422

    def test_infinity_rejected_at_schema_layer(self, client):
        import json

        raw_body = json.dumps(
            {
                "asset_returns": _ASSET_RETURNS,
                "factor_returns": {"MARKET": [float("inf")] * len(_ASSET_RETURNS)},
            },
            allow_nan=True,
        ).encode()

        response = client.post(
            "/api/v1/portfolio-theory/factor-model",
            content=raw_body,
            headers={"Content-Type": "application/json"},
        )

        assert response.status_code == 422

    def test_no_authentication_required(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/factor-model",
            json={"asset_returns": _ASSET_RETURNS, "factor_returns": {"MARKET": _FACTOR_A}},
        )

        assert response.status_code == 200


class TestFactorModelRateLimit:
    def test_endpoint_is_rate_limited(self, client):
        from app.core.config import get_settings

        settings = get_settings()
        payload = {"asset_returns": _ASSET_RETURNS, "factor_returns": {"MARKET": _FACTOR_A}}

        max_attempts = settings.RATE_LIMIT_CAPM_MAX_ATTEMPTS
        last_response = None
        for _ in range(max_attempts + 1):
            last_response = client.post("/api/v1/portfolio-theory/factor-model", json=payload)

        assert last_response.status_code == 429
        assert "Retry-After" in last_response.headers
