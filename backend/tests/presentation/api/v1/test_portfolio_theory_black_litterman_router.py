"""
Integration Tests: Portfolio Theory Router --
POST /portfolio-theory/black-litterman, /black-litterman/historical
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.application.use_cases.run_black_litterman_from_historical_data import (
    RunBlackLittermanFromHistoricalDataUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.portfolio_theory_dependencies import (
    get_run_black_litterman_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient

_BASE_DATE = date(2026, 1, 1)


def _bars(symbol: str, n: int, seed: int) -> list[HistoricalPriceBar]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.0), 1.0))
    return [
        HistoricalPriceBar(
            symbol=symbol,
            date=_BASE_DATE + timedelta(days=i),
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


def _returns_matrix(seed: int, n: int, num_assets: int) -> list[list[float]]:
    rng = np.random.default_rng(seed)
    return np.column_stack(
        [rng.normal(0.0008, 0.01 + 0.005 * i, n) for i in range(num_assets)]
    ).tolist()


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(provider):
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)
    resolver = ResolveHistoricalPortfolioReturnsUseCase(return_series_use_case)
    app.dependency_overrides[get_run_black_litterman_from_historical_data_use_case] = (
        lambda: RunBlackLittermanFromHistoricalDataUseCase(resolver)
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestBlackLittermanRawEndpoint:
    def test_valid_request_with_views_returns_full_result(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/black-litterman",
            json={
                "symbols": ["A", "B", "C"],
                "returns_matrix": _returns_matrix(1, 100, 3),
                "equilibrium_weights": [0.5, 0.3, 0.2],
                "views": [{"symbol": "A", "view_return": 0.15, "confidence": 0.8}],
                "optimization_type": "max_sharpe",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "symbols",
            "equilibrium_weights",
            "equilibrium_returns",
            "posterior_returns",
            "risk_aversion",
            "tau",
            "views",
            "weights",
            "expected_return",
            "volatility",
            "sharpe_ratio",
        }
        assert sum(body["weights"]) == pytest.approx(1.0, abs=1e-3)
        assert all(w >= -1e-6 for w in body["weights"])
        assert len(body["equilibrium_returns"]) == 3
        assert len(body["posterior_returns"]) == 3

    def test_no_views_defaults_to_equilibrium_posterior(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/black-litterman",
            json={
                "symbols": ["A", "B"],
                "returns_matrix": _returns_matrix(2, 80, 2),
                "equilibrium_weights": [0.6, 0.4],
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["posterior_returns"] == pytest.approx(body["equilibrium_returns"])

    def test_equilibrium_weights_not_summing_to_one_returns_400(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/black-litterman",
            json={
                "symbols": ["A", "B"],
                "returns_matrix": _returns_matrix(3, 80, 2),
                "equilibrium_weights": [0.9, 0.9],
            },
        )

        assert response.status_code == 400

    def test_malformed_view_missing_confidence_returns_422(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/black-litterman",
            json={
                "symbols": ["A", "B"],
                "returns_matrix": _returns_matrix(4, 80, 2),
                "equilibrium_weights": [0.5, 0.5],
                "views": [{"symbol": "A", "view_return": 0.1}],
            },
        )

        assert response.status_code == 422

    def test_view_confidence_out_of_range_returns_422(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/black-litterman",
            json={
                "symbols": ["A", "B"],
                "returns_matrix": _returns_matrix(5, 80, 2),
                "equilibrium_weights": [0.5, 0.5],
                "views": [{"symbol": "A", "view_return": 0.1, "confidence": 1.5}],
            },
        )

        assert response.status_code == 422

    def test_risk_parity_optimization_type_rejected_at_schema_layer(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/black-litterman",
            json={
                "symbols": ["A", "B"],
                "returns_matrix": _returns_matrix(6, 80, 2),
                "equilibrium_weights": [0.5, 0.5],
                "optimization_type": "risk_parity",
            },
        )

        assert response.status_code == 422

    def test_no_authentication_required(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/black-litterman",
            json={
                "symbols": ["A", "B"],
                "returns_matrix": _returns_matrix(7, 80, 2),
                "equilibrium_weights": [0.5, 0.5],
            },
        )

        assert response.status_code == 200


class TestBlackLittermanHistoricalEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))
        provider.set_bars("NVDA", _bars("NVDA", 60, seed=3))

        response = client.post(
            "/api/v1/portfolio-theory/black-litterman/historical",
            json={
                "symbols": ["AAPL", "MSFT", "NVDA"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-01",
                "equilibrium_weights": [0.5, 0.3, 0.2],
                "views": [{"symbol": "AAPL", "view_return": 0.12, "confidence": 0.7}],
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert sum(body["result"]["weights"]) == pytest.approx(1.0, abs=1e-3)

    def test_returns_unavailable_when_symbol_has_no_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.mark_unavailable("MSFT")

        response = client.post(
            "/api/v1/portfolio-theory/black-litterman/historical",
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-01",
                "equilibrium_weights": [0.5, 0.5],
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None

    def test_single_symbol_returns_422(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/black-litterman/historical",
            json={
                "symbols": ["AAPL"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-01",
                "equilibrium_weights": [1.0],
            },
        )

        assert response.status_code == 422

    def test_existing_raw_optimize_endpoint_still_works_unchanged(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/optimize",
            json={"returns_matrix": _returns_matrix(8, 60, 3), "optimization_type": "min_variance"},
        )

        assert response.status_code == 200
