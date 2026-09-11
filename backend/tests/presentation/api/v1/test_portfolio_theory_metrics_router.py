"""
Integration Tests: Portfolio Theory Router --
POST /portfolio-theory/metrics, /optimize, /efficient-frontier

No router-level tests existed for /optimize or /efficient-frontier
before this task (discovered during the Portfolio Theory audit) --
baseline coverage is added here alongside the new /metrics endpoint.
"""

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from tests.fakes.fake_redis_client import FakeRedisClient

_TWO_ASSET_RETURNS = [
    [0.01, 0.02],
    [-0.01, 0.01],
    [0.02, -0.005],
    [0.005, 0.015],
    [-0.005, 0.0],
]


@pytest.fixture
def client():
    redis_client = FakeRedisClient()
    app.dependency_overrides[get_redis_client] = lambda: redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestOptimizeEndpointBaseline:
    def test_min_variance_returns_valid_weights(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/optimize",
            json={"returns_matrix": _TWO_ASSET_RETURNS, "optimization_type": "min_variance"},
        )

        assert response.status_code == 200
        body = response.json()
        assert sum(body["weights"]) == pytest.approx(1.0, abs=1e-4)
        assert all(w >= -1e-6 for w in body["weights"])

    def test_max_sharpe_returns_valid_weights(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/optimize",
            json={
                "returns_matrix": _TWO_ASSET_RETURNS,
                "optimization_type": "max_sharpe",
                "risk_free_rate": 0.02,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert sum(body["weights"]) == pytest.approx(1.0, abs=1e-4)

    def test_invalid_optimization_type_rejected(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/optimize",
            json={"returns_matrix": _TWO_ASSET_RETURNS, "optimization_type": "not_a_real_type"},
        )

        assert response.status_code == 422


class TestEfficientFrontierEndpointBaseline:
    def test_returns_requested_number_of_points(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/efficient-frontier",
            json={"returns_matrix": _TWO_ASSET_RETURNS, "num_points": 5},
        )

        assert response.status_code == 200
        assert len(response.json()) == 5

    def test_excessive_num_points_rejected(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/efficient-frontier",
            json={"returns_matrix": _TWO_ASSET_RETURNS, "num_points": 1000},
        )

        assert response.status_code == 422


class TestPortfolioMetricsEndpoint:
    def test_equal_weight_two_assets_returns_full_metrics(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/metrics",
            json={
                "returns_matrix": _TWO_ASSET_RETURNS,
                "weights": [0.5, 0.5],
                "risk_free_rate": 0.02,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "expected_return",
            "variance",
            "volatility",
            "sharpe_ratio",
            "covariance_matrix",
            "correlation_matrix",
        }
        assert len(body["covariance_matrix"]) == 2
        assert len(body["correlation_matrix"]) == 2
        assert body["correlation_matrix"][0][0] == pytest.approx(1.0)
        assert body["correlation_matrix"][1][1] == pytest.approx(1.0)

    def test_metrics_reconcile_with_optimizer_for_the_optimizers_own_weights(self, client):
        """Cross-check: feeding the min-variance optimizer's own weights back into
        /metrics must reproduce the SAME expected_return/volatility -- proving both
        endpoints share one authoritative math path (PortfolioMathService)."""
        optimize_response = client.post(
            "/api/v1/portfolio-theory/optimize",
            json={"returns_matrix": _TWO_ASSET_RETURNS, "optimization_type": "min_variance"},
        ).json()

        metrics_response = client.post(
            "/api/v1/portfolio-theory/metrics",
            json={
                "returns_matrix": _TWO_ASSET_RETURNS,
                "weights": optimize_response["weights"],
                "risk_free_rate": 0.02,
            },
        ).json()

        assert metrics_response["expected_return"] == pytest.approx(
            optimize_response["expected_return"], abs=1e-4
        )
        assert metrics_response["volatility"] == pytest.approx(
            optimize_response["volatility"], abs=1e-4
        )

    def test_weights_not_summing_to_one_rejected(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/metrics",
            json={"returns_matrix": _TWO_ASSET_RETURNS, "weights": [0.2, 0.2], "risk_free_rate": 0.02},
        )

        assert response.status_code == 400

    def test_negative_weights_rejected(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/metrics",
            json={
                "returns_matrix": _TWO_ASSET_RETURNS,
                "weights": [1.5, -0.5],
                "risk_free_rate": 0.02,
            },
        )

        assert response.status_code == 400

    def test_weights_dimension_mismatch_rejected(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/metrics",
            json={"returns_matrix": _TWO_ASSET_RETURNS, "weights": [1.0], "risk_free_rate": 0.02},
        )

        assert response.status_code == 400

    def test_empty_returns_matrix_rejected(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/metrics",
            json={"returns_matrix": [], "weights": [], "risk_free_rate": 0.02},
        )

        assert response.status_code == 422  # min_length=2 at schema layer

    def test_single_row_returns_matrix_rejected_at_schema_layer(self, client):
        """schema-level min_length=2 rows rejects this before it reaches the domain layer."""
        response = client.post(
            "/api/v1/portfolio-theory/metrics",
            json={"returns_matrix": [[0.01, 0.02]], "weights": [0.5, 0.5], "risk_free_rate": 0.02},
        )

        assert response.status_code == 422

    def test_nan_weight_rejected_at_schema_layer(self, client):
        import json

        raw_body = json.dumps(
            {
                "returns_matrix": _TWO_ASSET_RETURNS,
                "weights": [float("nan"), 1.0],
                "risk_free_rate": 0.02,
            },
            allow_nan=True,
        ).encode()

        response = client.post(
            "/api/v1/portfolio-theory/metrics",
            content=raw_body,
            headers={"Content-Type": "application/json"},
        )

        assert response.status_code == 422

    def test_infinite_returns_matrix_value_rejected_at_schema_layer(self, client):
        import json

        raw_body = json.dumps(
            {
                "returns_matrix": [[0.01, float("inf")], [0.02, 0.01], [0.01, -0.01]],
                "weights": [0.5, 0.5],
                "risk_free_rate": 0.02,
            },
            allow_nan=True,
        ).encode()

        response = client.post(
            "/api/v1/portfolio-theory/metrics",
            content=raw_body,
            headers={"Content-Type": "application/json"},
        )

        assert response.status_code == 422

    def test_single_asset_full_allocation_succeeds(self, client):
        """Regression: single-asset covariance used to crash CVXPY in the
        optimizer path -- /metrics does not use CVXPY, but proves the shared
        PortfolioMathService.covariance_matrix handles 1 asset correctly."""
        response = client.post(
            "/api/v1/portfolio-theory/metrics",
            json={
                "returns_matrix": [[0.01], [-0.01], [0.02], [0.005], [-0.005]],
                "weights": [1.0],
                "risk_free_rate": 0.0,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["correlation_matrix"] == [[1.0]]

    def test_no_authentication_required(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/metrics",
            json={
                "returns_matrix": _TWO_ASSET_RETURNS,
                "weights": [0.5, 0.5],
                "risk_free_rate": 0.02,
            },
        )

        assert response.status_code == 200


class TestPortfolioMetricsRateLimit:
    def test_metrics_endpoint_is_rate_limited(self, client):
        from app.core.config import get_settings

        settings = get_settings()
        payload = {
            "returns_matrix": _TWO_ASSET_RETURNS,
            "weights": [0.5, 0.5],
            "risk_free_rate": 0.02,
        }

        max_attempts = settings.RATE_LIMIT_CAPM_MAX_ATTEMPTS
        last_response = None
        for _ in range(max_attempts + 1):
            last_response = client.post("/api/v1/portfolio-theory/metrics", json=payload)

        assert last_response.status_code == 429
        assert "Retry-After" in last_response.headers
