"""
Integration Tests: Market Data Router -- GET /market-data/historical

Menguji endpoint HTTP end-to-end lewat FastAPI TestClient, dengan
FakeHistoricalPriceRepository + FakeHistoricalMarketDataProvider
in-memory -- TANPA PostgreSQL/vendor eksternal sungguhan. Endpoint ini
publik (tanpa autentikasi), konsisten dengan /market-data/quote dan
/market-data/search yang sudah ada.
"""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_historical_market_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient


def _bar(day: int, close: str, symbol: str = "AAPL") -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=date(2026, 1, day),
        interval=PriceInterval.DAILY,
        open=Decimal(close),
        high=Decimal(close),
        low=Decimal(close),
        close=Decimal(close),
        adjusted_close=Decimal(close),
        volume=1000,
    )


@pytest.fixture
def repository() -> FakeHistoricalPriceRepository:
    return FakeHistoricalPriceRepository()


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(repository, provider):
    app.dependency_overrides[get_historical_market_data_use_case] = (
        lambda: GetHistoricalMarketDataUseCase(repository, provider)
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestGetHistoricalPrices:
    def test_returns_200_with_bars(self, client, provider):
        provider.set_bars("AAPL", [_bar(1, "100"), _bar(2, "101")])

        response = client.get(
            "/api/v1/market-data/historical?symbol=AAPL&start=2026-01-01&end=2026-01-02"
        )

        assert response.status_code == 200
        body = response.json()
        assert body["symbol"] == "AAPL"
        assert len(body["bars"]) == 2

    def test_no_authentication_required(self, client, provider):
        """Data historis harga adalah data publik, bukan data pribadi milik user manapun."""
        provider.set_bars("AAPL", [_bar(1, "100")])

        response = client.get(
            "/api/v1/market-data/historical?symbol=AAPL&start=2026-01-01&end=2026-01-01"
        )

        assert response.status_code == 200

    def test_provider_unavailable_returns_503(self, client, provider):
        provider.mark_unavailable("AAPL")

        response = client.get(
            "/api/v1/market-data/historical?symbol=AAPL&start=2026-01-01&end=2026-01-02"
        )

        assert response.status_code == 503

    def test_provider_error_returns_502(self, client, provider):
        """Vendor terpasang (mis. Massive) tapi permintaan spesifik ini gagal (auth/rate-limit/network) -- 502, bukan 503 atau 400 generik."""
        provider.mark_provider_error("AAPL")

        response = client.get(
            "/api/v1/market-data/historical?symbol=AAPL&start=2026-01-01&end=2026-01-02"
        )

        assert response.status_code == 502

    def test_invalid_date_range_returns_400(self, client):
        response = client.get(
            "/api/v1/market-data/historical?symbol=AAPL&start=2026-01-10&end=2026-01-01"
        )

        assert response.status_code == 400

    def test_oversized_range_returns_400(self, client):
        response = client.get(
            "/api/v1/market-data/historical?symbol=AAPL&start=2000-01-01&end=2026-01-01"
        )

        assert response.status_code == 400

    def test_missing_required_params_returns_422(self, client):
        response = client.get("/api/v1/market-data/historical?symbol=AAPL")

        assert response.status_code == 422

    def test_malformed_date_returns_422(self, client):
        response = client.get(
            "/api/v1/market-data/historical?symbol=AAPL&start=not-a-date&end=2026-01-02"
        )

        assert response.status_code == 422

    def test_oversized_symbol_returns_400(self, client):
        response = client.get(
            "/api/v1/market-data/historical?symbol="
            + "A" * 50
            + "&start=2026-01-01&end=2026-01-02"
        )

        assert response.status_code == 400

    def test_sql_injection_like_symbol_is_rejected_safely(self, client):
        """Symbol dengan karakter SQL-injection-like harus ditolak sebagai symbol tidak valid, bukan dieksekusi."""
        response = client.get(
            "/api/v1/market-data/historical?symbol='; DROP TABLE users;--&start=2026-01-01&end=2026-01-02"
        )

        assert response.status_code == 400

    def test_cached_data_returned_without_calling_provider_again(self, client, provider):
        provider.set_bars("AAPL", [_bar(1, "100"), _bar(2, "101")])

        client.get("/api/v1/market-data/historical?symbol=AAPL&start=2026-01-01&end=2026-01-02")
        client.get("/api/v1/market-data/historical?symbol=AAPL&start=2026-01-01&end=2026-01-02")

        assert provider.call_count == 1
