"""
Integration Tests: Risk Analytics Router -- POST /risk/var, /risk/var/historical,
POST /risk/monte-carlo, /risk/monte-carlo/historical

No router-level tests existed for the raw endpoints before this task --
the raw-endpoint tests here establish/prove their baseline behavior is
unaffected by the new historical-data variants (nothing in
risk_router.py's raw handlers changed).
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.calculate_var_from_historical_data import (
    CalculateVarFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.run_monte_carlo_from_historical_data import (
    RunMonteCarloFromHistoricalDataUseCase,
)
from app.application.use_cases.run_stress_test_from_historical_data import (
    RunStressTestFromHistoricalDataUseCase,
)
from app.core.config import get_settings
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.risk_analytics_dependencies import (
    get_calculate_var_from_historical_data_use_case,
    get_run_monte_carlo_from_historical_data_use_case,
    get_run_stress_test_from_historical_data_use_case,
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

    app.dependency_overrides[get_calculate_var_from_historical_data_use_case] = (
        lambda: CalculateVarFromHistoricalDataUseCase(return_series_use_case)
    )
    app.dependency_overrides[get_run_monte_carlo_from_historical_data_use_case] = (
        lambda: RunMonteCarloFromHistoricalDataUseCase(return_series_use_case, historical_use_case)
    )
    app.dependency_overrides[get_run_stress_test_from_historical_data_use_case] = (
        lambda: RunStressTestFromHistoricalDataUseCase(historical_use_case)
    )
    redis_client = FakeRedisClient()
    app.dependency_overrides[get_redis_client] = lambda: redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestRawVarEndpointUnchanged:
    def test_valid_returns_produce_var_metrics(self, client):
        response = client.post(
            "/api/v1/risk/var",
            json={"returns": [0.01, -0.02, 0.015, -0.01, 0.02, -0.015, 0.01], "confidence_level": 0.95},
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {"historical_var", "parametric_var", "conditional_var"}

    def test_too_few_returns_rejected(self, client):
        response = client.post("/api/v1/risk/var", json={"returns": [0.01]})

        assert response.status_code == 422


class TestRawMonteCarloEndpointUnchanged:
    def test_valid_input_produces_simulation_result(self, client):
        response = client.post(
            "/api/v1/risk/monte-carlo",
            json={
                "initial_price": 100.0,
                "expected_return": 0.08,
                "volatility": 0.2,
                "time_horizon_years": 1.0,
                "num_simulations": 500,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "mean_final_price",
            "median_final_price",
            "percentile_5",
            "percentile_95",
            "var_95",
            "probability_of_loss",
        }

    def test_negative_initial_price_rejected(self, client):
        response = client.post(
            "/api/v1/risk/monte-carlo",
            json={"initial_price": -1.0, "expected_return": 0.08, "volatility": 0.2},
        )

        assert response.status_code == 422


class TestVarHistoricalEndpoint:
    def test_valid_symbol_returns_available_var(self, client, provider):
        prices = [100.0 + i * 0.5 for i in range(60)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        response = client.post(
            "/api/v1/risk/var/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=59)),
                "confidence_level": 0.95,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"]["historical_var"] >= 0
        assert body["observations_used"] == 59

    def test_provider_unavailable_returns_200_with_unavailable_status(self, client, provider):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/risk/var/historical",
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

    def test_missing_symbol_returns_422(self, client):
        response = client.post(
            "/api/v1/risk/var/historical",
            json={"start_date": str(_BASE_DATE), "end_date": str(_BASE_DATE + timedelta(days=9))},
        )

        assert response.status_code == 422

    def test_start_after_end_returns_unavailable_not_error(self, client, provider):
        prices = [100.0 + i * 0.5 for i in range(60)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        response = client.post(
            "/api/v1/risk/var/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE + timedelta(days=59)),
                "end_date": str(_BASE_DATE),
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_invalid_date_format_returns_422(self, client):
        response = client.post(
            "/api/v1/risk/var/historical",
            json={"symbol": "AAPL", "start_date": "not-a-date", "end_date": str(_BASE_DATE)},
        )

        assert response.status_code == 422

    def test_confidence_level_out_of_range_returns_422(self, client):
        response = client.post(
            "/api/v1/risk/var/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=9)),
                "confidence_level": 1.5,
            },
        )

        assert response.status_code == 422

    def test_no_authentication_required(self, client, provider):
        prices = [100.0 + i * 0.5 for i in range(60)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        response = client.post(
            "/api/v1/risk/var/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=59)),
            },
        )

        assert response.status_code == 200


class TestMonteCarloHistoricalEndpoint:
    def test_valid_symbol_returns_available_simulation(self, client, provider):
        prices = [100.0 + i * 0.5 for i in range(60)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        response = client.post(
            "/api/v1/risk/monte-carlo/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=59)),
                "num_simulations": 300,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["initial_price"] == pytest.approx(prices[-1])
        assert body["expected_return"] is not None
        assert body["volatility"] is not None
        assert body["result"]["mean_final_price"] > 0

    def test_provider_unavailable_returns_unavailable_with_no_fabricated_params(
        self, client, provider
    ):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/risk/monte-carlo/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=9)),
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["initial_price"] is None
        assert body["expected_return"] is None
        assert body["volatility"] is None

    def test_excessive_num_simulations_rejected(self, client):
        response = client.post(
            "/api/v1/risk/monte-carlo/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=9)),
                "num_simulations": 10_000_000,
            },
        )

        assert response.status_code == 422

    def test_zero_time_horizon_rejected(self, client):
        response = client.post(
            "/api/v1/risk/monte-carlo/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=9)),
                "time_horizon_years": 0,
            },
        )

        assert response.status_code == 422


class TestStressTestHistoricalEndpoint:
    def test_returns_available_with_portfolio_value_derived_from_last_close(
        self, client, provider
    ):
        provider.set_bars("AAPL", [_bar("AAPL", i, 100.0 + i) for i in range(10)])

        response = client.post(
            "/api/v1/risk/stress-test/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=9)),
                "shares": 10,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["last_close"] == pytest.approx(109.0)
        assert body["portfolio_value"] == pytest.approx(1090.0)
        assert len(body["result"]) == 4  # 4 non-CUSTOM predefined scenarios
        assert body["observations_used"] == 10

    def test_unavailable_when_provider_has_no_data(self, client, provider):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/risk/stress-test/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=9)),
                "shares": 10,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None
        assert body["reason"] is not None
        assert body["last_close"] is None

    def test_shares_must_be_positive(self, client):
        response = client.post(
            "/api/v1/risk/stress-test/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=9)),
                "shares": 0,
            },
        )

        assert response.status_code == 422

    def test_no_authentication_required(self, client, provider):
        provider.set_bars("AAPL", [_bar("AAPL", i, 100.0) for i in range(5)])

        response = client.post(
            "/api/v1/risk/stress-test/historical",
            json={
                "symbol": "AAPL",
                "start_date": str(_BASE_DATE),
                "end_date": str(_BASE_DATE + timedelta(days=4)),
                "shares": 1,
            },
        )

        assert response.status_code == 200

    def test_existing_raw_stress_test_endpoint_still_works_unchanged(self, client):
        response = client.get("/api/v1/risk/stress-test", params={"portfolio_value": 10_000.0})

        assert response.status_code == 200
        body = response.json()
        assert len(body) == 4
        assert set(body[0].keys()) == {
            "scenario",
            "price_shock_percent",
            "portfolio_value_before",
            "portfolio_value_after",
            "absolute_loss",
            "percent_loss",
        }


class TestRiskAnalyticsRateLimit:
    def test_historical_endpoints_share_the_risk_analytics_rate_limit_category(
        self, client, provider
    ):
        settings = get_settings()
        prices = [100.0 + i * 0.5 for i in range(60)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        payload = {
            "symbol": "AAPL",
            "start_date": str(_BASE_DATE),
            "end_date": str(_BASE_DATE + timedelta(days=59)),
        }

        max_attempts = settings.RATE_LIMIT_RISK_ANALYTICS_MAX_ATTEMPTS
        last_response = None
        for _ in range(max_attempts + 1):
            last_response = client.post("/api/v1/risk/var/historical", json=payload)

        assert last_response.status_code == 429
        assert "Retry-After" in last_response.headers
