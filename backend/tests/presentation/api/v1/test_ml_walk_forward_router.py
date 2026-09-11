"""
Integration Tests: ML Walk-Forward Backtesting Router -- POST /ml/backtest/walk-forward

Menguji endpoint HTTP end-to-end lewat FastAPI TestClient, dengan
FakeHistoricalMarketDataProvider in-memory -- TANPA vendor eksternal
sungguhan. Endpoint ini SENGAJA tidak memerlukan JWT, pola yang SAMA
dengan endpoint quant/historis stateless lain yang sudah ada
(POST /portfolio-theory/capm/historical, POST /ml/train, dst): tidak
menyimpan/mengakses data milik user manapun, hanya menerima
symbol + rentang tanggal + konfigurasi lalu mengembalikan hasil
komputasi murni (public market data, bukan data pribadi).
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_ml_walk_forward_backtest import (
    RunMLWalkForwardBacktestUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.ml_walk_forward_dependencies import (
    get_run_ml_walk_forward_backtest_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient

_BASE_DATE = date(2024, 1, 1)


def _bar(symbol: str, day_offset: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=_BASE_DATE + timedelta(days=day_offset),
        interval=PriceInterval.DAILY,
        open=Decimal(str(close)),
        high=Decimal(str(close)),
        low=Decimal(str(close)),
        close=Decimal(str(close)),
        adjusted_close=Decimal(str(close)),
        volume=1000,
    )


def _deterministic_bars(symbol: str, n=170, seed=5) -> list[HistoricalPriceBar]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.5), 1.0))
    return [_bar(symbol, i, p) for i, p in enumerate(prices)]


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(provider):
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    app.dependency_overrides[get_run_ml_walk_forward_backtest_use_case] = (
        lambda: RunMLWalkForwardBacktestUseCase(historical_use_case)
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def _payload(**overrides) -> dict:
    payload = {
        "symbol": "AAPL",
        "start_date": _BASE_DATE.isoformat(),
        "end_date": (_BASE_DATE + timedelta(days=169)).isoformat(),
        "training_window": 130,
        "retrain_every": 15,
    }
    payload.update(overrides)
    return payload


class TestWalkForwardBacktestEndpoint:
    def test_available_with_synthetic_data(self, client, provider):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))

        response = client.post("/api/v1/ml/backtest/walk-forward", json=_payload())

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["symbol"] == "AAPL"
        assert body["num_predictions"] == 40
        assert body["equity_curve"] is not None
        assert 0.0 <= body["ml_accuracy"] <= 1.0

    def test_requires_no_authentication(self, client, provider):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))
        response = client.post("/api/v1/ml/backtest/walk-forward", json=_payload())
        assert response.status_code != 401
        assert response.status_code != 403

    def test_provider_unavailable_returns_200_with_unavailable_status(self, client, provider):
        provider.mark_unavailable("AAPL")

        response = client.post("/api/v1/ml/backtest/walk-forward", json=_payload())

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["reason"] is not None
        assert body["equity_curve"] is None

    def test_no_data_at_all_returns_unavailable(self, client):
        response = client.post("/api/v1/ml/backtest/walk-forward", json=_payload())

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_invalid_training_window_rejected_at_schema_level(self, client):
        response = client.post(
            "/api/v1/ml/backtest/walk-forward", json=_payload(training_window=0)
        )
        assert response.status_code == 422

    def test_invalid_window_mode_rejected_at_schema_level(self, client):
        response = client.post(
            "/api/v1/ml/backtest/walk-forward", json=_payload(window_mode="time_travel")
        )
        assert response.status_code == 422

    def test_negative_training_window_rejected(self, client):
        response = client.post(
            "/api/v1/ml/backtest/walk-forward", json=_payload(training_window=-5)
        )
        assert response.status_code == 422

    def test_zero_prediction_horizon_rejected(self, client):
        response = client.post(
            "/api/v1/ml/backtest/walk-forward", json=_payload(prediction_horizon=0)
        )
        assert response.status_code == 422

    def test_zero_retrain_every_rejected(self, client):
        response = client.post(
            "/api/v1/ml/backtest/walk-forward", json=_payload(retrain_every=0)
        )
        assert response.status_code == 422

    def test_excessively_large_training_window_rejected_at_schema_level(self, client):
        """Bounded input: an absurdly large training_window must not reach the domain layer at all."""
        response = client.post(
            "/api/v1/ml/backtest/walk-forward", json=_payload(training_window=10_000)
        )
        assert response.status_code == 422

    def test_excessively_large_prediction_horizon_rejected_at_schema_level(self, client):
        response = client.post(
            "/api/v1/ml/backtest/walk-forward", json=_payload(prediction_horizon=10_000)
        )
        assert response.status_code == 422

    def test_excessively_large_retrain_every_rejected_at_schema_level(self, client):
        response = client.post(
            "/api/v1/ml/backtest/walk-forward", json=_payload(retrain_every=10_000)
        )
        assert response.status_code == 422

    def test_invalid_date_range_returns_unavailable(self, client, provider):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))
        response = client.post(
            "/api/v1/ml/backtest/walk-forward",
            json=_payload(
                start_date=(_BASE_DATE + timedelta(days=169)).isoformat(),
                end_date=_BASE_DATE.isoformat(),
            ),
        )
        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_malformed_payload_returns_422(self, client):
        response = client.post("/api/v1/ml/backtest/walk-forward", json={"symbol": "AAPL"})
        assert response.status_code == 422

    def test_response_never_labels_synthetic_result_as_real_market_data(self, client, provider):
        """Sanity check that the response schema/content contains no misleading claim of real-market performance."""
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))
        response = client.post("/api/v1/ml/backtest/walk-forward", json=_payload())

        assert response.status_code == 200
        text = response.text.lower()
        assert "real market" not in text
        assert "live market" not in text
