"""
Integration Tests: Fama-French Router --
POST /fama-french/five-factor/estimate, /five-factor/estimate/historical
"""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.estimate_fama_french_five_factor_from_historical_data import (
    EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.fama_french_dependencies import (
    get_estimate_fama_french_five_factor_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient

# Genuinely independent (non-collinear) fixed series -- NOT linear
# transforms of one another, so the 5-factor design matrix has full rank.
_ASSET_EXCESS = [0.02141, -0.02456, 0.00518, -0.00468, -0.00353, -0.00116, -0.0192, -0.00132, -0.00765, 0.03423]
_MARKET_EXCESS = [0.00226, -0.00353, -0.00281, -0.00668, -0.01055, -0.00391, 0.00482, -0.00239, 0.00958, -0.002]
_SMB = [0.00015, 0.00927, 0.00327, -0.00303, -0.0011, 0.00324, 0.01161, -0.00162, -0.00146, 0.00601]
_HML = [-0.00443, -0.00146, 0.00441, 0.0029, 0.00046, 0.00335, -0.01414, 0.00511, -0.0048, -0.00834]
_RMW = [0.00111, 0.0028, -0.00178, -0.00431, 0.0001, -0.00021, 0.00562, 0.00299, 0.00078, 0.00445]
_CMA = [-0.00062, -0.00278, 0.00175, 0.00175, -0.00064, -0.00235, 0.00069, -0.00748, 0.00207, 0.00147]

_VALID_RAW_PAYLOAD = {
    "asset_excess_returns": _ASSET_EXCESS,
    "market_excess_returns": _MARKET_EXCESS,
    "smb_returns": _SMB,
    "hml_returns": _HML,
    "rmw_returns": _RMW,
    "cma_returns": _CMA,
}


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
    app.dependency_overrides[get_estimate_fama_french_five_factor_from_historical_data_use_case] = (
        lambda: EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase(
            GetReturnSeriesUseCase(historical_use_case)
        )
    )
    redis_client = FakeRedisClient()
    app.dependency_overrides[get_redis_client] = lambda: redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def _seed(provider, symbol: str, prices: list[float]) -> None:
    provider.set_bars(symbol, [_bar(symbol, i + 1, p) for i, p in enumerate(prices)])


class TestFiveFactorRawEndpoint:
    def test_valid_request_returns_full_result(self, client):
        response = client.post(
            "/api/v1/fama-french/five-factor/estimate", json=_VALID_RAW_PAYLOAD
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "alpha",
            "beta_market",
            "beta_smb",
            "beta_hml",
            "beta_rmw",
            "beta_cma",
            "residuals",
            "predicted_returns",
            "r_squared",
            "adjusted_r_squared",
        }
        assert len(body["residuals"]) == 10

    def test_too_few_observations_rejected_at_schema_layer(self, client):
        response = client.post(
            "/api/v1/fama-french/five-factor/estimate",
            json={
                "asset_excess_returns": [0.01] * 5,
                "market_excess_returns": [0.01] * 5,
                "smb_returns": [0.01] * 5,
                "hml_returns": [0.01] * 5,
                "rmw_returns": [0.01] * 5,
                "cma_returns": [0.01] * 5,
            },
        )

        assert response.status_code == 422

    def test_missing_factor_returns_422(self, client):
        response = client.post(
            "/api/v1/fama-french/five-factor/estimate",
            json={
                "asset_excess_returns": [0.01] * 10,
                "market_excess_returns": [0.01] * 10,
                "smb_returns": [0.01] * 10,
                "hml_returns": [0.01] * 10,
            },
        )

        assert response.status_code == 422

    def test_constant_factor_rank_deficient_returns_400(self, client):
        response = client.post(
            "/api/v1/fama-french/five-factor/estimate",
            json={
                **_VALID_RAW_PAYLOAD,
                "cma_returns": [0.005] * 10,  # constant -> rank-deficient
            },
        )

        assert response.status_code == 400

    def test_no_authentication_required(self, client):
        response = client.post(
            "/api/v1/fama-french/five-factor/estimate", json=_VALID_RAW_PAYLOAD
        )

        assert response.status_code == 200


class TestFiveFactorHistoricalEndpoint:
    def test_unavailable_without_factors(self, client, provider):
        _seed(provider, "AAPL", [100, 101, 103, 102, 105, 107, 106, 108, 110, 109, 111])
        _seed(provider, "SPY", [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8, 54.1])

        response = client.post(
            "/api/v1/fama-french/five-factor/estimate/historical",
            json={
                "asset_symbol": "AAPL",
                "market_symbol": "SPY",
                "start_date": "2026-01-01",
                "end_date": "2026-01-11",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None
        assert "RMW" in body["reason"]
        assert "CMA" in body["reason"]

    def test_available_when_all_factors_supplied(self, client, provider):
        _seed(provider, "AAPL", [100, 101, 103, 102, 105, 107, 106, 108, 110, 109, 111])
        _seed(provider, "SPY", [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8, 54.1])

        response = client.post(
            "/api/v1/fama-french/five-factor/estimate/historical",
            json={
                "asset_symbol": "AAPL",
                "market_symbol": "SPY",
                "start_date": "2026-01-01",
                "end_date": "2026-01-11",
                "smb_returns": _SMB,
                "hml_returns": _HML,
                "rmw_returns": _RMW,
                "cma_returns": _CMA,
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
            "beta_rmw",
            "beta_cma",
            "residuals",
            "predicted_returns",
            "r_squared",
            "adjusted_r_squared",
        }

    def test_partial_factors_still_unavailable(self, client, provider):
        """SMB+HML alone (FF3-style) is NOT sufficient for FF5."""
        _seed(provider, "AAPL", [100, 101, 103, 102, 105, 107, 106, 108, 110, 109, 111])
        _seed(provider, "SPY", [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8, 54.1])

        response = client.post(
            "/api/v1/fama-french/five-factor/estimate/historical",
            json={
                "asset_symbol": "AAPL",
                "market_symbol": "SPY",
                "start_date": "2026-01-01",
                "end_date": "2026-01-11",
                "smb_returns": _SMB,
                "hml_returns": _HML,
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_no_authentication_required(self, client, provider):
        _seed(provider, "AAPL", [100, 101])
        _seed(provider, "SPY", [50, 51])

        response = client.post(
            "/api/v1/fama-french/five-factor/estimate/historical",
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
            "/api/v1/fama-french/five-factor/estimate/historical",
            json={"asset_symbol": "AAPL"},
        )

        assert response.status_code == 422

    def test_existing_ff3_endpoints_still_work_unchanged(self, client):
        """Proves this task did not alter the existing FF3 raw-array endpoint contract."""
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


class TestFiveFactorRateLimit:
    def test_endpoint_is_rate_limited(self, client):
        from app.core.config import get_settings

        settings = get_settings()

        max_attempts = settings.RATE_LIMIT_FAMA_FRENCH_MAX_ATTEMPTS
        last_response = None
        for _ in range(max_attempts + 1):
            last_response = client.post(
                "/api/v1/fama-french/five-factor/estimate", json=_VALID_RAW_PAYLOAD
            )

        assert last_response.status_code == 429
        assert "Retry-After" in last_response.headers
