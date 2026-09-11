"""
Integration Tests: Research Router -- POST /research/analyze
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


def _synthetic_prices(n=100, seed=1):
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.1, 1.0), 1.0))
    return prices


@pytest.fixture
def client():
    redis_client = FakeRedisClient()
    app.dependency_overrides[get_redis_client] = lambda: redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestAnalyzeEndpointBacktestOnly:
    def test_valid_request_backtest_only_returns_null_optional_sections(self, client):
        response = client.post(
            "/api/v1/research/analyze",
            json={
                "prices": _synthetic_prices(),
                "short_window": 5,
                "long_window": 20,
                "include_risk": False,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "backtest",
            "risk",
            "benchmark",
            "factor",
            "ml_comparison",
            "insights",
        }
        assert body["risk"] is None
        assert body["factor"] is None
        assert body["ml_comparison"] is None
        assert len(body["insights"]) >= 2

    def test_default_include_risk_true_populates_risk_section(self, client):
        response = client.post(
            "/api/v1/research/analyze",
            json={"prices": _synthetic_prices(), "short_window": 5, "long_window": 20},
        )

        assert response.status_code == 200
        assert response.json()["risk"] is not None


class TestAnalyzeEndpointFullSections:
    def test_factor_and_ml_sections_populated_when_supplied(self, client):
        prices = _synthetic_prices(seed=2)
        features = [[prices[max(0, i - 1)], float(i)] for i in range(len(prices))]
        rng = np.random.default_rng(3)

        response = client.post(
            "/api/v1/research/analyze",
            json={
                "prices": prices,
                "short_window": 5,
                "long_window": 20,
                "factor_returns": {"MKT": rng.normal(0, 0.01, len(prices) - 1).tolist()},
                "ml_features": features,
                "ml_training_window": 30,
                "ml_retrain_every": 10,
                "ml_min_training_observations": 10,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["factor"] is not None
        assert body["ml_comparison"] is not None
        assert set(body["factor"].keys()) == {
            "alpha",
            "factor_loadings",
            "residuals",
            "predicted_returns",
            "r_squared",
            "adjusted_r_squared",
        }
        assert "ml_total_return" in body["ml_comparison"]
        assert "baseline_total_return" in body["ml_comparison"]


class TestValidation:
    def test_too_few_prices_rejected_at_schema_layer(self, client):
        response = client.post(
            "/api/v1/research/analyze",
            json={"prices": [100.0, 101.0], "short_window": 5, "long_window": 20},
        )

        assert response.status_code == 422

    def test_nan_rejected_at_schema_layer(self, client):
        payload = {"prices": _synthetic_prices(), "short_window": 5, "long_window": 20}
        payload["prices"][0] = float("nan")

        response = _post_raw_json(client, "/api/v1/research/analyze", payload)

        assert response.status_code == 422

    def test_short_window_gte_long_window_rejected(self, client):
        """
        Mirrors the SAME guard already enforced by POST /backtest/run
        (MovingAverageCrossoverStrategy itself raises ValueError for an
        invalid window pair) -- must be a clean 400, not an unhandled 500.
        """
        response = client.post(
            "/api/v1/research/analyze",
            json={
                "prices": _synthetic_prices(),
                "short_window": 20,
                "long_window": 20,
                "include_risk": False,
            },
        )

        assert response.status_code == 400

    def test_factor_returns_length_mismatch_returns_422(self, client):
        response = client.post(
            "/api/v1/research/analyze",
            json={
                "prices": _synthetic_prices(),
                "short_window": 5,
                "long_window": 20,
                "include_risk": False,
                "factor_returns": {"MKT": [0.01, 0.02]},
            },
        )

        assert response.status_code == 422

    def test_ml_training_window_too_large_returns_422(self, client):
        prices = _synthetic_prices()
        features = [[prices[max(0, i - 1)], float(i)] for i in range(len(prices))]

        response = client.post(
            "/api/v1/research/analyze",
            json={
                "prices": prices,
                "short_window": 5,
                "long_window": 20,
                "include_risk": False,
                "ml_features": features,
                "ml_training_window": 5000,
                "ml_min_training_observations": 10,
            },
        )

        assert response.status_code == 422


class TestNoAuthentication:
    def test_no_authentication_required(self, client):
        response = client.post(
            "/api/v1/research/analyze",
            json={
                "prices": _synthetic_prices(),
                "short_window": 5,
                "long_window": 20,
                "include_risk": False,
            },
        )

        assert response.status_code == 200


class TestExistingEndpointsUnchanged:
    def test_backtest_run_endpoint_unchanged(self, client):
        response = client.post(
            "/api/v1/backtest/run",
            json={
                "prices": _synthetic_prices(),
                "short_window": 5,
                "long_window": 20,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
            },
        )

        assert response.status_code == 200
        assert set(response.json().keys()) == {
            "total_return",
            "annualized_return",
            "annualized_volatility",
            "sharpe_ratio",
            "sortino_ratio",
            "calmar_ratio",
            "max_drawdown",
            "max_drawdown_duration",
            "recovery_duration",
            "recovery_factor",
            "num_trades",
            "win_rate",
            "equity_curve",
            "gross_return",
            "total_transaction_cost",
            "benchmark_return",
            "alpha",
            "beta",
            "trades",
            "trade_stats",
        }

    def test_risk_var_endpoint_unchanged(self, client):
        response = client.post(
            "/api/v1/risk/var",
            json={"returns": [0.01, -0.02, 0.015, -0.01, 0.02, -0.015, 0.01], "confidence_level": 0.95},
        )

        assert response.status_code == 200
        assert set(response.json().keys()) == {"historical_var", "parametric_var", "conditional_var"}

    def test_ml_compare_endpoint_unchanged(self, client):
        prices = _synthetic_prices()
        features = [[prices[max(0, i - 1)], float(i)] for i in range(len(prices))]

        response = client.post(
            "/api/v1/ml/return-prediction/compare",
            json={
                "features": features,
                "prices": prices,
                "training_window": 15,
                "retrain_every": 5,
                "min_training_observations": 10,
            },
        )

        assert response.status_code == 200
        assert "ml_outperformed" in response.json()


class TestRateLimit:
    def test_endpoint_is_rate_limited(self, client):
        from app.core.config import get_settings

        settings = get_settings()
        payload = {
            "prices": _synthetic_prices(),
            "short_window": 5,
            "long_window": 20,
            "include_risk": False,
        }

        max_attempts = settings.RATE_LIMIT_ML_WALK_FORWARD_MAX_ATTEMPTS
        last_response = None
        for _ in range(max_attempts + 1):
            last_response = client.post("/api/v1/research/analyze", json=payload)

        assert last_response.status_code == 429
        assert "Retry-After" in last_response.headers
