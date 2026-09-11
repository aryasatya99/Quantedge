"""
Integration Tests: Reports Router

Menguji endpoint HTTP end-to-end lewat FastAPI TestClient, dengan JWT
sungguhan (register + login), FakeHoldingRepository dan
FakeMarketDataRepository in-memory -- TANPA memerlukan
PostgreSQL/provider eksternal sungguhan.

Fokus khusus: membuktikan (bukan berasumsi) bahwa User A tidak pernah
bisa melihat data laporan portfolio User B -- endpoint ini tidak
menerima ID apa pun di path/query, selalu men-generate laporan untuk
user dari JWT yang sedang login (lihat catatan di reports_router.py).
"""

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.add_holding import AddHoldingUseCase
from app.application.use_cases.generate_portfolio_report import GeneratePortfolioReportUseCase
from app.application.use_cases.login_user import LoginUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from app.main import app
from app.presentation.dependencies.auth_dependencies import get_login_use_case, get_register_use_case
from app.presentation.dependencies.portfolio_dependencies import get_add_holding_use_case
from app.presentation.dependencies.report_dependencies import (
    get_generate_portfolio_report_use_case,
)
from tests.fakes.fake_holding_repository import FakeHoldingRepository
from tests.fakes.fake_market_data_repository import FakeMarketDataRepository
from tests.fakes.fake_redis_client import FakeRedisClient
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository

TTL_SECONDS = 604800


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
    app.dependency_overrides[get_generate_portfolio_report_use_case] = (
        lambda: GeneratePortfolioReportUseCase(holding_repository, market_data_repository)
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


class TestSuccessfulReport:
    def test_returns_200_with_full_schema(self, client, market_data_repository):
        token = _register_and_login(client, "user-a@example.com")
        _add_holding(client, token, symbol="AAPL", quantity="10", price="100")
        market_data_repository.set_price("AAPL", 150.0)

        response = client.get("/api/v1/reports/portfolio", headers=_auth_headers(token))

        assert response.status_code == 200
        body = response.json()
        for key in (
            "period",
            "summary",
            "performance",
            "risk",
            "allocation",
            "holdings",
            "transactions",
            "generated_at",
        ):
            assert key in body

    def test_summary_reflects_holdings(self, client, market_data_repository):
        token = _register_and_login(client, "user-a@example.com")
        _add_holding(client, token, symbol="AAPL", quantity="10", price="100")
        market_data_repository.set_price("AAPL", 150.0)

        response = client.get("/api/v1/reports/portfolio", headers=_auth_headers(token))

        summary = response.json()["summary"]
        assert summary["portfolio_value"] == pytest.approx(1500.0)
        assert summary["total_pnl"] == pytest.approx(500.0)

    def test_empty_portfolio_returns_empty_holdings(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.get("/api/v1/reports/portfolio", headers=_auth_headers(token))

        assert response.status_code == 200
        assert response.json()["holdings"] == []

    def test_risk_metrics_unavailable_fields_are_null(self, client, market_data_repository):
        token = _register_and_login(client, "user-a@example.com")
        _add_holding(client, token, symbol="AAPL", quantity="10", price="100")
        market_data_repository.set_price("AAPL", 150.0)

        response = client.get("/api/v1/reports/portfolio", headers=_auth_headers(token))

        risk = response.json()["risk"]
        assert risk["volatility"] is None
        assert risk["sharpe_ratio"] is None
        assert risk["value_at_risk_95"] is None
        assert len(risk["stress_tests"]) > 0


class TestAuthorization:
    def test_missing_token_is_rejected(self, client):
        response = client.get("/api/v1/reports/portfolio")

        assert response.status_code in (401, 403)

    def test_invalid_token_returns_401(self, client):
        response = client.get(
            "/api/v1/reports/portfolio", headers=_auth_headers("not-a-real-token")
        )

        assert response.status_code == 401

    def test_user_cannot_see_another_users_holdings_in_report(
        self, client, market_data_repository
    ):
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        _add_holding(client, token_a, symbol="AAPL", quantity="10", price="100")
        _add_holding(client, token_b, symbol="GOOGL", quantity="3", price="500")
        market_data_repository.set_price("AAPL", 150.0)
        market_data_repository.set_price("GOOGL", 600.0)

        response_a = client.get("/api/v1/reports/portfolio", headers=_auth_headers(token_a))
        response_b = client.get("/api/v1/reports/portfolio", headers=_auth_headers(token_b))

        symbols_a = [h["symbol"] for h in response_a.json()["holdings"]]
        symbols_b = [h["symbol"] for h in response_b.json()["holdings"]]
        assert symbols_a == ["AAPL"]
        assert symbols_b == ["GOOGL"]


class TestInvalidInput:
    def test_start_date_after_end_date_returns_400(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.get(
            "/api/v1/reports/portfolio?start=2026-06-01&end=2026-01-01",
            headers=_auth_headers(token),
        )

        assert response.status_code == 400

    def test_malformed_date_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.get(
            "/api/v1/reports/portfolio?start=not-a-date",
            headers=_auth_headers(token),
        )

        assert response.status_code == 422

    def test_valid_custom_period_returns_200(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.get(
            "/api/v1/reports/portfolio?start=2026-01-01&end=2026-06-01",
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        assert response.json()["period"]["label"] == "Custom"


class TestPortfolioReportExtendedSummary:
    def test_summary_includes_quant_unavailable_fields(self, client, market_data_repository):
        token = _register_and_login(client, "user-a@example.com")
        _add_holding(client, token, symbol="AAPL", quantity="10", price="100")
        market_data_repository.set_price("AAPL", 150.0)

        response = client.get("/api/v1/reports/portfolio", headers=_auth_headers(token))

        summary = response.json()["summary"]
        assert summary["cash_balance"] is None
        assert summary["realized_pnl"] is None
        assert summary["number_of_holdings"] == 1

        quant = response.json()["quant"]
        assert quant["beta"] is None
        assert quant["alpha"] is None
        assert quant["sharpe_ratio"] is None
        assert quant["kelly_fraction"] is None
        assert quant["unavailable_note"] != ""


class TestSubReportEndpoints:
    def test_performance_endpoint_returns_performance_section(self, client, market_data_repository):
        token = _register_and_login(client, "user-a@example.com")
        _add_holding(client, token, symbol="AAPL", quantity="10", price="100")
        market_data_repository.set_price("AAPL", 150.0)

        response = client.get("/api/v1/reports/performance", headers=_auth_headers(token))

        assert response.status_code == 200
        body = response.json()
        assert "performance" in body
        assert body["performance"]["total_return_percent"] == pytest.approx(50.0)
        assert "holdings" not in body

    def test_risk_endpoint_returns_risk_section(self, client, market_data_repository):
        token = _register_and_login(client, "user-a@example.com")
        _add_holding(client, token, symbol="AAPL", quantity="10", price="100")
        market_data_repository.set_price("AAPL", 150.0)

        response = client.get("/api/v1/reports/risk", headers=_auth_headers(token))

        assert response.status_code == 200
        body = response.json()
        assert "risk" in body
        assert len(body["risk"]["stress_tests"]) > 0
        assert body["risk"]["volatility"] is None

    def test_holdings_endpoint_returns_holdings_and_allocation(
        self, client, market_data_repository
    ):
        token = _register_and_login(client, "user-a@example.com")
        _add_holding(client, token, symbol="AAPL", quantity="10", price="100")
        market_data_repository.set_price("AAPL", 150.0)

        response = client.get("/api/v1/reports/holdings", headers=_auth_headers(token))

        assert response.status_code == 200
        body = response.json()
        assert len(body["holdings"]) == 1
        assert len(body["allocation"]) == 1

    def test_quant_endpoint_returns_quant_section(self, client, market_data_repository):
        token = _register_and_login(client, "user-a@example.com")
        _add_holding(client, token, symbol="AAPL", quantity="10", price="100")
        market_data_repository.set_price("AAPL", 150.0)

        response = client.get("/api/v1/reports/quant", headers=_auth_headers(token))

        assert response.status_code == 200
        body = response.json()
        assert body["quant"]["beta"] is None
        assert body["quant"]["unavailable_note"] != ""

    def test_all_sub_endpoints_require_authentication(self, client):
        for path in ("performance", "risk", "holdings", "quant"):
            response = client.get(f"/api/v1/reports/{path}")
            assert response.status_code in (401, 403)

    def test_sub_endpoints_do_not_leak_other_users_holdings(self, client, market_data_repository):
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        _add_holding(client, token_a, symbol="AAPL", quantity="10", price="100")
        _add_holding(client, token_b, symbol="GOOGL", quantity="3", price="500")
        market_data_repository.set_price("AAPL", 150.0)
        market_data_repository.set_price("GOOGL", 600.0)

        response_a = client.get("/api/v1/reports/holdings", headers=_auth_headers(token_a))
        response_b = client.get("/api/v1/reports/holdings", headers=_auth_headers(token_b))

        symbols_a = [h["symbol"] for h in response_a.json()["holdings"]]
        symbols_b = [h["symbol"] for h in response_b.json()["holdings"]]
        assert symbols_a == ["AAPL"]
        assert symbols_b == ["GOOGL"]

    def test_sub_endpoints_reject_invalid_date_range(self, client):
        token = _register_and_login(client, "user-a@example.com")

        for path in ("performance", "risk", "holdings", "quant"):
            response = client.get(
                f"/api/v1/reports/{path}?start=2026-06-01&end=2026-01-01",
                headers=_auth_headers(token),
            )
            assert response.status_code == 400
