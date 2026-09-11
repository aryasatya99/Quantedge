"""
Integration Tests: Kelly Criterion Router -- POST /kelly/calculate, /kelly/historical

No router-level tests existed for the raw endpoint before this task --
the raw-endpoint tests here establish/prove its baseline behavior is
unaffected by the new historical-data variant (nothing in
kelly_router.py's raw handler changed).
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.calculate_kelly_from_historical_data import (
    CalculateKellyFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.core.config import get_settings
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.kelly_dependencies import (
    get_calculate_kelly_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient

_BASE_DATE = date(2026, 1, 1)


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


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(provider):
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)

    app.dependency_overrides[get_calculate_kelly_from_historical_data_use_case] = (
        lambda: CalculateKellyFromHistoricalDataUseCase(return_series_use_case)
    )
    redis_client = FakeRedisClient()
    app.dependency_overrides[get_redis_client] = lambda: redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestRawKellyEndpointUnchanged:
    def test_binary_mode_still_works(self, client):
        response = client.post(
            "/api/v1/kelly/calculate",
            json={"mode": "binary", "win_probability": 0.6, "win_loss_ratio": 1.5},
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {"kelly_fraction", "half_kelly_fraction", "expected_growth_rate"}

    def test_continuous_mode_still_works(self, client):
        response = client.post(
            "/api/v1/kelly/calculate",
            json={"mode": "continuous", "expected_return": 0.001, "variance": 0.0004},
        )

        assert response.status_code == 200

    def test_binary_mode_missing_fields_still_rejected(self, client):
        response = client.post("/api/v1/kelly/calculate", json={"mode": "binary"})

        assert response.status_code == 422

    def test_zero_variance_still_rejected_at_schema_layer(self, client):
        response = client.post(
            "/api/v1/kelly/calculate",
            json={"mode": "continuous", "expected_return": 0.001, "variance": 0.0},
        )

        assert response.status_code == 422  # variance gt=0 at schema layer, unchanged


class TestKellyHistoricalEndpoint:
    def test_valid_symbol_returns_available_kelly(self, client, provider):
        prices = [100 + 10 * ((-1) ** (i // 5)) + i * 0.3 for i in range(100)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        response = client.post(
            "/api/v1/kelly/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=99)),
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["expected_return"] is not None
        assert body["variance"] is not None
        assert body["result"]["kelly_fraction"] >= 0

    def test_flat_prices_return_unavailable_not_fabricated(self, client, provider):
        provider.set_bars("AAPL", [_bar("AAPL", i, 100.0) for i in range(10)])

        response = client.post(
            "/api/v1/kelly/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=9)),
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None

    def test_provider_unavailable_returns_unavailable(self, client, provider):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/kelly/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=9)),
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_missing_symbol_returns_422(self, client):
        response = client.post(
            "/api/v1/kelly/historical",
            json={"start_date": str(_BASE_DATE), "end_date": str(_BASE_DATE + timedelta(days=9))},
        )

        assert response.status_code == 422

    def test_no_mode_field_accepted_since_only_continuous_is_supported(self, client, provider):
        """The historical schema has no `mode` field at all -- extra unknown fields are ignored by default."""
        prices = [100.0 + i * 0.5 for i in range(60)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        response = client.post(
            "/api/v1/kelly/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=59)),
                "mode": "binary",
            },
        )

        assert response.status_code == 200

    def test_no_authentication_required(self, client, provider):
        prices = [100.0 + i * 0.5 for i in range(60)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        response = client.post(
            "/api/v1/kelly/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=59)),
            },
        )

        assert response.status_code == 200


class TestKellyRateLimit:
    def test_kelly_historical_has_its_own_rate_limit_category(self, client, provider):
        settings = get_settings()
        prices = [100.0 + i * 0.5 for i in range(60)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        payload = {
            "symbol": "AAPL",
            "start_date": str(_BASE_DATE),
            "end_date": str(_BASE_DATE + timedelta(days=59)),
        }

        max_attempts = settings.RATE_LIMIT_KELLY_MAX_ATTEMPTS
        last_response = None
        for _ in range(max_attempts + 1):
            last_response = client.post("/api/v1/kelly/historical", json=payload)

        assert last_response.status_code == 429
        assert "Retry-After" in last_response.headers
