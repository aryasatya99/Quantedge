"""Integration Tests: Event-Driven Backtest Router -- POST /api/v1/backtests"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_event_driven_backtest import RunEventDrivenBacktestUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.event_driven_backtest_dependencies import (
    get_run_event_driven_backtest_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient


def _bars(symbol: str, n: int, seed: int = 5) -> list[HistoricalPriceBar]:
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


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(provider):
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    app.dependency_overrides[get_run_event_driven_backtest_use_case] = (
        lambda: RunEventDrivenBacktestUseCase(historical_use_case)
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


_BASE_REQUEST = {
    "symbol": "BINANCE:BTCUSDT",
    "timeframe": "1D",
    "start_date": "2026-01-01",
    "end_date": "2026-06-01",
    "initial_capital": 10000,
    "strategy": "sma_crossover",
    "strategy_parameters": {"fast_period": 5, "slow_period": 15},
    "commission": 0.001,
    "slippage": 0.0005,
    "position_sizing_method": "fixed_fraction",
    "position_size": 0.5,
}


class TestRunEventDrivenBacktestEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        provider.set_bars("BINANCE:BTCUSDT", _bars("BINANCE:BTCUSDT", 150))

        response = client.post("/api/v1/backtests", json=_BASE_REQUEST)

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert "equity_curve" in body["result"]
        assert "drawdown_curve" in body["result"]
        assert "trades" in body["result"]
        assert "orders" in body["result"]
        assert "summary" in body["result"]
        assert body["result"]["summary"]["initial_capital"] == 10000.0

    def test_no_authentication_required(self, client, provider):
        provider.set_bars("BINANCE:BTCUSDT", _bars("BINANCE:BTCUSDT", 150))
        response = client.post("/api/v1/backtests", json=_BASE_REQUEST)
        assert response.status_code == 200

    def test_returns_unavailable_status_not_error_when_provider_unavailable(self, client, provider):
        provider.mark_unavailable("BINANCE:BTCUSDT")
        response = client.post("/api/v1/backtests", json=_BASE_REQUEST)
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None
        assert body["reason"]

    def test_returns_unavailable_when_too_few_observations(self, client, provider):
        provider.set_bars("BINANCE:BTCUSDT", _bars("BINANCE:BTCUSDT", 5))
        response = client.post("/api/v1/backtests", json=_BASE_REQUEST)
        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_rejects_start_date_after_end_date(self, client, provider):
        request = dict(_BASE_REQUEST, start_date="2026-06-01", end_date="2026-01-01")
        response = client.post("/api/v1/backtests", json=request)
        assert response.status_code == 422

    def test_rejects_non_positive_initial_capital(self, client, provider):
        request = dict(_BASE_REQUEST, initial_capital=0)
        response = client.post("/api/v1/backtests", json=request)
        assert response.status_code == 422

    def test_rejects_negative_commission(self, client, provider):
        request = dict(_BASE_REQUEST, commission=-0.01)
        response = client.post("/api/v1/backtests", json=request)
        assert response.status_code == 422

    def test_rejects_unknown_strategy(self, client, provider):
        request = dict(_BASE_REQUEST, strategy="not_a_real_strategy")
        response = client.post("/api/v1/backtests", json=request)
        assert response.status_code == 422

    def test_rejects_invalid_timeframe(self, client, provider):
        request = dict(_BASE_REQUEST, timeframe="2h")
        response = client.post("/api/v1/backtests", json=request)
        assert response.status_code == 422

    def test_ema_crossover_strategy_runs_end_to_end(self, client, provider):
        provider.set_bars("BINANCE:BTCUSDT", _bars("BINANCE:BTCUSDT", 150, seed=7))
        request = dict(
            _BASE_REQUEST,
            strategy="ema_crossover",
            strategy_parameters={"fast_period": 8, "slow_period": 21},
        )
        response = client.post("/api/v1/backtests", json=request)
        assert response.status_code == 200
        assert response.json()["status"] == "AVAILABLE"

    def test_rsi_mean_reversion_strategy_runs_end_to_end(self, client, provider):
        provider.set_bars("BINANCE:BTCUSDT", _bars("BINANCE:BTCUSDT", 150, seed=9))
        request = dict(
            _BASE_REQUEST,
            strategy="rsi_mean_reversion",
            strategy_parameters={"rsi_period": 14, "oversold": 30, "overbought": 70},
        )
        response = client.post("/api/v1/backtests", json=request)
        assert response.status_code == 200
        assert response.json()["status"] == "AVAILABLE"

    def test_bad_strategy_parameters_return_400(self, client, provider):
        provider.set_bars("BINANCE:BTCUSDT", _bars("BINANCE:BTCUSDT", 150))
        request = dict(
            _BASE_REQUEST,
            strategy_parameters={"fast_period": 20, "slow_period": 5},  # fast >= slow, invalid
        )
        response = client.post("/api/v1/backtests", json=request)
        assert response.status_code == 400

    def test_optional_benchmark_produces_excess_return(self, client, provider):
        provider.set_bars("BINANCE:BTCUSDT", _bars("BINANCE:BTCUSDT", 150, seed=3))
        provider.set_bars("SPY", _bars("SPY", 150, seed=11))
        request = dict(_BASE_REQUEST, benchmark="SPY")
        response = client.post("/api/v1/backtests", json=request)
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"]["summary"]["benchmark_return"] is not None

    def test_bare_crypto_pair_symbol_rejected_with_clear_error_not_provider_failure(
        self, client, provider
    ):
        """M24 Phase 1 regression: 'BTCUSDT' (missing the 'BINANCE:' exchange
        prefix) must be rejected at the request boundary with a message
        explaining the canonical format is required -- NOT silently
        misrouted to the equities provider, and NOT an opaque
        UNAVAILABLE/vendor-failure response."""
        request = dict(_BASE_REQUEST, symbol="BTCUSDT")
        response = client.post("/api/v1/backtests", json=request)

        assert response.status_code == 400
        detail = response.json()["detail"]
        assert "BINANCE:BTCUSDT" in detail
        # Never reached the provider at all -- proves this is a request-
        # boundary rejection, not a downstream provider failure surfaced
        # as a 400.
        assert provider.call_count == 0

    def test_binance_prefixed_symbol_still_works_after_the_validation_fix(self, client, provider):
        provider.set_bars("BINANCE:BTCUSDT", _bars("BINANCE:BTCUSDT", 150))
        response = client.post("/api/v1/backtests", json=_BASE_REQUEST)
        assert response.status_code == 200
        assert response.json()["status"] == "AVAILABLE"

    def test_ordinary_equity_symbol_still_works_after_the_validation_fix(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 150, seed=13))
        request = dict(_BASE_REQUEST, symbol="AAPL")
        response = client.post("/api/v1/backtests", json=request)
        assert response.status_code == 200
        assert response.json()["status"] == "AVAILABLE"
