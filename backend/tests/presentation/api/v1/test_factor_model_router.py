"""
Integration Tests: Factor Model Router

Menguji endpoint HTTP end-to-end lewat FastAPI TestClient, dengan JWT
sungguhan (register + login), FakeHoldingRepository dan
FakeMarketDataRepository in-memory -- TANPA memerlukan
PostgreSQL/provider eksternal sungguhan.

Fokus khusus: membuktikan bahwa User A tidak pernah bisa melihat
analisis factor model portfolio User B -- endpoint ini tidak menerima
ID apa pun di path/query, selalu menganalisis portfolio user dari JWT
yang sedang login.
"""

import json

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.add_holding import AddHoldingUseCase
from app.application.use_cases.analyze_factor_model import AnalyzeFactorModelUseCase
from app.application.use_cases.login_user import LoginUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from app.main import app
from app.presentation.dependencies.auth_dependencies import get_login_use_case, get_register_use_case
from app.presentation.dependencies.factor_model_dependencies import (
    get_analyze_factor_model_use_case,
)
from app.presentation.dependencies.portfolio_dependencies import get_add_holding_use_case
from tests.fakes.fake_holding_repository import FakeHoldingRepository
from tests.fakes.fake_market_data_repository import FakeMarketDataRepository
from tests.fakes.fake_redis_client import FakeRedisClient
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository

TTL_SECONDS = 604800

_ASSET_RETURNS = [0.01, 0.02, -0.01, 0.03, -0.02, 0.015, 0.005, -0.005, 0.02, 0.01]
_MARKET_RETURNS = [0.008, 0.018, -0.008, 0.025, -0.015, 0.012, 0.004, -0.004, 0.018, 0.009]


@pytest.fixture
def holding_repository() -> FakeHoldingRepository:
    return FakeHoldingRepository()


@pytest.fixture
def market_data_repository() -> FakeMarketDataRepository:
    return FakeMarketDataRepository()


@pytest.fixture
def client(holding_repository, market_data_repository):
    user_repository = FakeUserRepository()
    refresh_token_repository = FakeRefreshTokenRepository()
    password_hasher = PasswordHasher()
    jwt_handler = JWTHandler()
    redis_client = FakeRedisClient()

    app.dependency_overrides[get_register_use_case] = lambda: RegisterUserUseCase(
        user_repository=user_repository,
        refresh_token_repository=refresh_token_repository,
        password_hasher=password_hasher,
        jwt_handler=jwt_handler,
        refresh_token_ttl_seconds=TTL_SECONDS,
    )
    app.dependency_overrides[get_login_use_case] = lambda: LoginUseCase(
        user_repository=user_repository,
        refresh_token_repository=refresh_token_repository,
        password_hasher=password_hasher,
        jwt_handler=jwt_handler,
        refresh_token_ttl_seconds=TTL_SECONDS,
    )
    app.dependency_overrides[get_add_holding_use_case] = lambda: AddHoldingUseCase(holding_repository)
    app.dependency_overrides[get_analyze_factor_model_use_case] = (
        lambda: AnalyzeFactorModelUseCase(holding_repository, market_data_repository)
    )
    # P1-3: rate limiter di /auth/register & /auth/login membaca Redis
    # langsung lewat get_redis_client -- wajib di-override juga.
    app.dependency_overrides[get_redis_client] = lambda: redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def _register_and_login(client, email: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Str0ngPassw0rd!", "full_name": "Test User"},
    )
    return response.json()["access_token"]


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _add_holding(client, token: str, symbol: str = "AAPL", quantity="10", price="100") -> dict:
    response = client.post(
        "/api/v1/portfolio/holdings",
        json={"symbol": symbol, "quantity": quantity, "average_buy_price": price},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    return response.json()


class TestListAvailableFactors:
    def test_returns_whitelist_without_authentication(self, client):
        response = client.get("/api/v1/factors/available")

        assert response.status_code == 200
        factor_ids = [f["factor_id"] for f in response.json()]
        assert set(factor_ids) == {
            "MARKET",
            "SIZE",
            "VALUE",
            "MOMENTUM",
            "QUALITY",
            "LOW_VOLATILITY",
        }


class TestAnalyzeFactorModel:
    def test_authenticated_request_succeeds(self, client, market_data_repository):
        token = _register_and_login(client, "user-a@example.com")
        _add_holding(client, token, symbol="AAPL", quantity="10", price="100")
        market_data_repository.set_price("AAPL", 150.0)

        response = client.post(
            "/api/v1/factors/analyze",
            json={"factor_ids": ["MARKET"]},
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["portfolio_value"] == pytest.approx(1500.0)
        assert body["factors"][0]["status"] == "UNAVAILABLE"

    def test_factor_available_with_return_series(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.post(
            "/api/v1/factors/analyze",
            json={
                "factor_ids": ["MARKET"],
                "asset_returns": _ASSET_RETURNS,
                "factor_returns": {"MARKET": _MARKET_RETURNS},
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        factor = response.json()["factors"][0]
        assert factor["status"] == "AVAILABLE"
        assert factor["exposure"] is not None
        assert factor["contribution"] is not None

    def test_unauthenticated_request_is_rejected(self, client):
        response = client.post("/api/v1/factors/analyze", json={"factor_ids": ["MARKET"]})

        assert response.status_code in (401, 403)

    def test_unknown_factor_id_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.post(
            "/api/v1/factors/analyze",
            json={"factor_ids": ["NOT_A_REAL_FACTOR"]},
            headers=_auth_headers(token),
        )

        assert response.status_code == 422

    def test_empty_factor_list_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.post(
            "/api/v1/factors/analyze",
            json={"factor_ids": []},
            headers=_auth_headers(token),
        )

        assert response.status_code == 422

    def test_malformed_payload_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.post(
            "/api/v1/factors/analyze",
            json={"factor_ids": "MARKET"},
            headers=_auth_headers(token),
        )

        assert response.status_code == 422

    def test_nan_in_asset_returns_is_rejected(self, client):
        """
        httpx (klien standar) menolak NaN/Infinity secara lokal sebelum
        request terkirim -- jadi kirim body JSON mentah lewat `content=`
        (meniru klien non-standar/curl yang bisa saja mengirim literal
        NaN) untuk benar-benar menguji validator Pydantic di server.
        """
        token = _register_and_login(client, "user-a@example.com")
        raw_body = json.dumps(
            {"factor_ids": ["MARKET"], "asset_returns": [0.01, float("nan"), 0.02]}
        ).encode()

        response = client.post(
            "/api/v1/factors/analyze",
            content=raw_body,
            headers={**_auth_headers(token), "Content-Type": "application/json"},
        )

        assert response.status_code == 422

    def test_infinity_in_factor_returns_is_rejected(self, client):
        token = _register_and_login(client, "user-a@example.com")
        raw_body = json.dumps(
            {
                "factor_ids": ["MARKET"],
                "asset_returns": [0.01, 0.02],
                "factor_returns": {"MARKET": [0.01, float("inf")]},
            }
        ).encode()

        response = client.post(
            "/api/v1/factors/analyze",
            content=raw_body,
            headers={**_auth_headers(token), "Content-Type": "application/json"},
        )

        assert response.status_code == 422

    def test_too_many_factors_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.post(
            "/api/v1/factors/analyze",
            json={
                "factor_ids": [
                    "MARKET",
                    "SIZE",
                    "VALUE",
                    "MOMENTUM",
                    "QUALITY",
                    "LOW_VOLATILITY",
                    "MARKET",
                ]
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 422


class TestOwnershipIsolation:
    def test_user_cannot_see_another_users_portfolio_value(self, client, market_data_repository):
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        _add_holding(client, token_a, symbol="AAPL", quantity="10", price="100")
        _add_holding(client, token_b, symbol="GOOGL", quantity="3", price="500")
        market_data_repository.set_price("AAPL", 150.0)
        market_data_repository.set_price("GOOGL", 600.0)

        response_a = client.post(
            "/api/v1/factors/analyze",
            json={"factor_ids": ["MARKET"]},
            headers=_auth_headers(token_a),
        )
        response_b = client.post(
            "/api/v1/factors/analyze",
            json={"factor_ids": ["MARKET"]},
            headers=_auth_headers(token_b),
        )

        assert response_a.json()["portfolio_value"] == pytest.approx(1500.0)
        assert response_b.json()["portfolio_value"] == pytest.approx(1800.0)
