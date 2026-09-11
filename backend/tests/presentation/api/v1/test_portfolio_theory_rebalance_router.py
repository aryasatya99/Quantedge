"""
Integration Tests: Portfolio Theory Router --
POST /portfolio-theory/rebalance/historical (Milestone 20)
"""

import json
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
from app.application.use_cases.run_portfolio_rebalancing_from_historical_data import (
    RunPortfolioRebalancingFromHistoricalDataUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.portfolio_theory_dependencies import (
    get_run_portfolio_rebalancing_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient


def _bars(symbol: str, n: int, seed: int) -> list[HistoricalPriceBar]:
    rng = np.random.default_rng(seed)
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


def _post_raw_json(client, url: str, payload: dict):
    body = json.dumps(payload, allow_nan=True)
    return client.post(url, content=body, headers={"Content-Type": "application/json"})


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(provider):
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)
    resolver = ResolveHistoricalPortfolioReturnsUseCase(return_series_use_case)

    app.dependency_overrides[get_run_portfolio_rebalancing_from_historical_data_use_case] = (
        lambda: RunPortfolioRebalancingFromHistoricalDataUseCase(resolver)
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


_URL = "/api/v1/portfolio-theory/rebalance/historical"


class TestRebalanceHistoricalEndpoint:
    def test_periodic_monthly_returns_available(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 90, seed=2))
        provider.set_bars("NVDA", _bars("NVDA", 90, seed=3))

        response = client.post(
            _URL,
            json={
                "symbols": ["AAPL", "MSFT", "NVDA"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [0.4, 0.3, 0.3],
                "mode": "PERIODIC",
                "frequency": "MONTHLY",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert all(np.isfinite(v) for v in body["result"]["net_equity_curve"])
        assert body["result"]["gross_return"] == pytest.approx(body["result"]["total_return"])
        assert body["result"]["total_transaction_cost"] == 0.0

    def test_threshold_mode_with_transaction_costs(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 90, seed=2))

        response = client.post(
            _URL,
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [0.5, 0.5],
                "mode": "THRESHOLD",
                "threshold": 0.02,
                "transaction_cost_pct": 0.001,
                "fixed_fee": 1.0,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        result = body["result"]
        if result["num_rebalances"] > 0:
            assert result["total_return"] <= result["gross_return"]
            assert result["total_transaction_cost"] > 0
        assert len(result["events"]) == result["num_rebalances"]

    def test_missing_symbol_returns_unavailable(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90, seed=1))
        provider.mark_unavailable("MSFT")

        response = client.post(
            _URL,
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [0.5, 0.5],
                "mode": "PERIODIC",
                "frequency": "MONTHLY",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None
        assert body["reason"] is not None

    def test_target_weights_length_mismatch_returns_unavailable(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 90, seed=2))

        response = client.post(
            _URL,
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [0.5, 0.3, 0.2],
                "mode": "PERIODIC",
                "frequency": "MONTHLY",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"

    def test_invalid_weight_sum_returns_400(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 90, seed=2))

        response = client.post(
            _URL,
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [0.9, 0.9],
                "mode": "PERIODIC",
                "frequency": "MONTHLY",
            },
        )

        assert response.status_code == 400

    def test_negative_weights_rejected(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 90, seed=2))

        response = client.post(
            _URL,
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [1.5, -0.5],
                "mode": "PERIODIC",
                "frequency": "MONTHLY",
            },
        )

        assert response.status_code == 400

    def test_periodic_mode_without_frequency_rejected(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 90, seed=2))

        response = client.post(
            _URL,
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [0.5, 0.5],
                "mode": "PERIODIC",
            },
        )

        assert response.status_code == 400

    def test_threshold_mode_without_threshold_rejected(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 90, seed=2))

        response = client.post(
            _URL,
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [0.5, 0.5],
                "mode": "THRESHOLD",
            },
        )

        assert response.status_code == 400

    def test_invalid_mode_rejected_by_schema(self, client, provider):
        response = client.post(
            _URL,
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [0.5, 0.5],
                "mode": "DAILY",
            },
        )

        assert response.status_code == 422

    def test_negative_fixed_fee_rejected(self, client, provider):
        response = client.post(
            _URL,
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [0.5, 0.5],
                "mode": "PERIODIC",
                "frequency": "MONTHLY",
                "fixed_fee": -1.0,
            },
        )

        assert response.status_code == 422

    def test_nan_threshold_rejected(self, client, provider):
        response = _post_raw_json(
            client,
            _URL,
            {
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [0.5, 0.5],
                "mode": "THRESHOLD",
                "threshold": float("nan"),
            },
        )

        assert response.status_code == 422

    def test_infinity_transaction_cost_pct_rejected(self, client, provider):
        response = _post_raw_json(
            client,
            _URL,
            {
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-31",
                "target_weights": [0.5, 0.5],
                "mode": "PERIODIC",
                "frequency": "MONTHLY",
                "transaction_cost_pct": float("inf"),
            },
        )

        assert response.status_code == 422

    def test_insufficient_observations_returns_unavailable(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 90, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 90, seed=2))

        response = client.post(
            _URL,
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-01-01",
                "target_weights": [0.5, 0.5],
                "mode": "PERIODIC",
                "frequency": "MONTHLY",
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"
