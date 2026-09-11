"""
Integration Tests: Fama-French Router -- POST /fama-french/estimate/historical

Fokus HANYA pada endpoint historical-data baru (endpoint raw-array
/estimate sudah ada sebelumnya tanpa test router khusus -- tidak
diubah sama sekali di task ini).
"""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.estimate_fama_french_from_historical_data import (
    EstimateFamaFrenchFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.fama_french_dependencies import (
    get_estimate_fama_french_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient


def _bar(symbol: str, day: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=date(2026, 1, day),
        interval=PriceInterval.DAILY,
        open=Decimal(str(close)),
        high=Decimal(str(close)),
        low=Decimal(str(close)),
        close=Decimal(str(close)),
        adjusted_close=Decimal(str(close)),
        volume=1000,
    )


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(provider):
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    app.dependency_overrides[get_estimate_fama_french_from_historical_data_use_case] = (
        lambda: EstimateFamaFrenchFromHistoricalDataUseCase(
            GetReturnSeriesUseCase(historical_use_case)
        )
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def _seed(provider, symbol: str, prices: list[float]) -> None:
    provider.set_bars(symbol, [_bar(symbol, i + 1, p) for i, p in enumerate(prices)])


class TestFamaFrenchHistoricalEndpoint:
    def test_unavailable_without_smb_hml(self, client, provider):
        _seed(provider, "AAPL", [100, 101, 103, 102, 105, 107, 106, 108, 110, 109])
        _seed(provider, "SPY", [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8])

        response = client.post(
            "/api/v1/fama-french/estimate/historical",
            json={
                "asset_symbol": "AAPL",
                "market_symbol": "SPY",
                "start_date": "2026-01-01",
                "end_date": "2026-01-10",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None
        assert "SMB" in body["reason"]

    def test_available_when_smb_hml_supplied(self, client, provider):
        _seed(provider, "AAPL", [100, 101, 103, 102, 105, 107, 106, 108, 110, 109])
        _seed(provider, "SPY", [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8])

        response = client.post(
            "/api/v1/fama-french/estimate/historical",
            json={
                "asset_symbol": "AAPL",
                "market_symbol": "SPY",
                "start_date": "2026-01-01",
                "end_date": "2026-01-10",
                "smb_returns": [0.001, 0.002, -0.001, 0.003, 0.0, -0.002, 0.001, -0.001, 0.002],
                "hml_returns": [-0.001, 0.0, 0.002, -0.002, 0.001, 0.0, -0.001, 0.001, -0.002],
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert set(body["result"].keys()) == {
            "alpha",
            "beta_market",
            "beta_smb",
            "beta_hml",
            "residuals",
            "predicted_returns",
            "r_squared",
            "adjusted_r_squared",
        }

    def test_no_authentication_required(self, client, provider):
        _seed(provider, "AAPL", [100, 101])
        _seed(provider, "SPY", [50, 51])

        response = client.post(
            "/api/v1/fama-french/estimate/historical",
            json={
                "asset_symbol": "AAPL",
                "market_symbol": "SPY",
                "start_date": "2026-01-01",
                "end_date": "2026-01-02",
            },
        )

        assert response.status_code == 200

    def test_malformed_payload_returns_422(self, client):
        response = client.post(
            "/api/v1/fama-french/estimate/historical",
            json={"asset_symbol": "AAPL"},
        )

        assert response.status_code == 422

    def test_existing_raw_array_fama_french_endpoint_still_works_unchanged(self, client):
        """Membuktikan kontrak lama tidak berubah sama sekali."""
        response = client.post(
            "/api/v1/fama-french/estimate",
            json={
                "asset_excess_returns": [0.012, -0.005, 0.020, 0.008, -0.010, 0.015, 0.003, -0.002, 0.006, 0.001],
                "market_excess_returns": [0.010, -0.004, 0.018, 0.006, -0.008, 0.012, 0.002, -0.001, 0.005, 0.0],
                "smb_returns": [0.001, 0.002, -0.001, 0.003, 0.0, -0.002, 0.001, -0.001, 0.002, 0.0],
                "hml_returns": [-0.001, 0.0, 0.002, -0.002, 0.001, 0.0, -0.001, 0.001, -0.002, 0.001],
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "alpha",
            "beta_market",
            "beta_smb",
            "beta_hml",
            "residuals",
            "predicted_returns",
            "r_squared",
            "adjusted_r_squared",
        }
