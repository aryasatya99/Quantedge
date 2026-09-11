"""
Integration Tests: ML Walk-Forward Run Router --
POST /ml/backtest/walk-forward/runs, GET /ml/backtest/walk-forward/runs,
GET /ml/backtest/walk-forward/runs/{run_id}

Menguji endpoint HTTP end-to-end lewat FastAPI TestClient, dengan JWT
sungguhan (register + login), FakeMLWalkForwardRunRepository dan
FakeHistoricalMarketDataProvider in-memory -- TANPA PostgreSQL/vendor
eksternal sungguhan.

Fokus khusus: membuktikan bahwa User A tidak pernah bisa melihat
walk-forward run milik User B (404/403), pola IDOR yang sama dengan
test_strategy_backtest_historical_router.py.
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.delete_ml_walk_forward_run import DeleteMLWalkForwardRunUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_ml_walk_forward_run import (
    GetMLWalkForwardRunUseCase,
    ListMLWalkForwardRunsUseCase,
)
from app.application.use_cases.login_user import LoginUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.application.use_cases.run_ml_walk_forward_backtest import (
    RunMLWalkForwardBacktestUseCase,
)
from app.application.use_cases.save_ml_walk_forward_run import SaveMLWalkForwardRunUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from app.main import app
from app.presentation.dependencies.auth_dependencies import get_login_use_case, get_register_use_case
from app.presentation.dependencies.ml_walk_forward_run_dependencies import (
    get_delete_ml_walk_forward_run_use_case,
    get_get_ml_walk_forward_run_use_case,
    get_list_ml_walk_forward_runs_use_case,
    get_save_ml_walk_forward_run_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_ml_walk_forward_run_repository import FakeMLWalkForwardRunRepository
from tests.fakes.fake_redis_client import FakeRedisClient
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository

TTL_SECONDS = 604800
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
def run_repository() -> FakeMLWalkForwardRunRepository:
    return FakeMLWalkForwardRunRepository()


@pytest.fixture
def client(provider, run_repository):
    user_repository = FakeUserRepository()
    refresh_token_repository = FakeRefreshTokenRepository()
    password_hasher = PasswordHasher()
    jwt_handler = JWTHandler()
    redis_client = FakeRedisClient()
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    backtest_use_case = RunMLWalkForwardBacktestUseCase(historical_use_case)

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
    app.dependency_overrides[get_save_ml_walk_forward_run_use_case] = (
        lambda: SaveMLWalkForwardRunUseCase(backtest_use_case, run_repository)
    )
    app.dependency_overrides[get_get_ml_walk_forward_run_use_case] = (
        lambda: GetMLWalkForwardRunUseCase(run_repository)
    )
    app.dependency_overrides[get_list_ml_walk_forward_runs_use_case] = (
        lambda: ListMLWalkForwardRunsUseCase(run_repository)
    )
    app.dependency_overrides[get_delete_ml_walk_forward_run_use_case] = (
        lambda: DeleteMLWalkForwardRunUseCase(run_repository)
    )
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


class TestSaveEndpointAuthentication:
    def test_requires_authentication(self, client, provider):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))
        response = client.post("/api/v1/ml/backtest/walk-forward/runs", json=_payload())
        assert response.status_code in (401, 403)

    def test_authenticated_user_can_save_a_run(self, client, provider):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))
        token = _register_and_login(client, "user-a@example.com")

        response = client.post(
            "/api/v1/ml/backtest/walk-forward/runs",
            json=_payload(),
            headers=_auth_headers(token),
        )

        assert response.status_code == 201
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["symbol"] == "AAPL"
        assert "id" in body

    def test_malformed_payload_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")
        response = client.post(
            "/api/v1/ml/backtest/walk-forward/runs",
            json={"symbol": "AAPL"},
            headers=_auth_headers(token),
        )
        assert response.status_code == 422


class TestListEndpoint:
    def test_requires_authentication(self, client):
        response = client.get("/api/v1/ml/backtest/walk-forward/runs")
        assert response.status_code in (401, 403)

    def test_lists_only_the_caller_users_own_runs(self, client, provider):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")

        client.post(
            "/api/v1/ml/backtest/walk-forward/runs", json=_payload(), headers=_auth_headers(token_a)
        )
        client.post(
            "/api/v1/ml/backtest/walk-forward/runs", json=_payload(), headers=_auth_headers(token_b)
        )

        response_a = client.get(
            "/api/v1/ml/backtest/walk-forward/runs", headers=_auth_headers(token_a)
        )

        assert response_a.status_code == 200
        assert len(response_a.json()) == 1

    def test_empty_list_when_no_runs_saved(self, client):
        token = _register_and_login(client, "user-a@example.com")
        response = client.get(
            "/api/v1/ml/backtest/walk-forward/runs", headers=_auth_headers(token)
        )
        assert response.status_code == 200
        assert response.json() == []


class TestGetOneEndpoint:
    def test_requires_authentication(self, client):
        response = client.get(
            "/api/v1/ml/backtest/walk-forward/runs/00000000-0000-0000-0000-000000000000"
        )
        assert response.status_code in (401, 403)

    def test_nonexistent_run_returns_404(self, client):
        token = _register_and_login(client, "user-a@example.com")
        response = client.get(
            "/api/v1/ml/backtest/walk-forward/runs/00000000-0000-0000-0000-000000000000",
            headers=_auth_headers(token),
        )
        assert response.status_code == 404

    def test_owner_can_retrieve_their_own_run(self, client, provider):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))
        token = _register_and_login(client, "user-a@example.com")
        created = client.post(
            "/api/v1/ml/backtest/walk-forward/runs", json=_payload(), headers=_auth_headers(token)
        ).json()

        response = client.get(
            f"/api/v1/ml/backtest/walk-forward/runs/{created['id']}",
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        assert response.json()["id"] == created["id"]

    def test_non_owner_cannot_retrieve_another_users_run(self, client, provider):
        """The core IDOR check for this feature: User B must never see User A's saved run."""
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = client.post(
            "/api/v1/ml/backtest/walk-forward/runs", json=_payload(), headers=_auth_headers(token_a)
        ).json()

        response = client.get(
            f"/api/v1/ml/backtest/walk-forward/runs/{created['id']}",
            headers=_auth_headers(token_b),
        )

        assert response.status_code == 403

    def test_no_cross_user_data_leakage_in_error_response(self, client, provider):
        provider.set_bars("SECRETCO", _deterministic_bars("SECRETCO"))
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = client.post(
            "/api/v1/ml/backtest/walk-forward/runs",
            json=_payload(symbol="SECRETCO"),
            headers=_auth_headers(token_a),
        ).json()

        response = client.get(
            f"/api/v1/ml/backtest/walk-forward/runs/{created['id']}",
            headers=_auth_headers(token_b),
        )

        assert response.status_code == 403
        assert "SECRETCO" not in response.text


class TestDeleteEndpoint:
    def test_requires_authentication(self, client):
        response = client.delete(
            "/api/v1/ml/backtest/walk-forward/runs/00000000-0000-0000-0000-000000000000"
        )
        assert response.status_code in (401, 403)

    def test_nonexistent_run_returns_404(self, client):
        token = _register_and_login(client, "user-a@example.com")
        response = client.delete(
            "/api/v1/ml/backtest/walk-forward/runs/00000000-0000-0000-0000-000000000000",
            headers=_auth_headers(token),
        )
        assert response.status_code == 404

    def test_owner_can_delete_their_own_run(self, client, provider):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))
        token = _register_and_login(client, "user-a@example.com")
        created = client.post(
            "/api/v1/ml/backtest/walk-forward/runs", json=_payload(), headers=_auth_headers(token)
        ).json()

        response = client.delete(
            f"/api/v1/ml/backtest/walk-forward/runs/{created['id']}",
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        assert "message" in response.json()

        # The run must actually be gone afterwards.
        follow_up = client.get(
            f"/api/v1/ml/backtest/walk-forward/runs/{created['id']}",
            headers=_auth_headers(token),
        )
        assert follow_up.status_code == 404

    def test_non_owner_cannot_delete_another_users_run(self, client, provider):
        """The core IDOR check for delete: User B must never be able to delete User A's saved run."""
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = client.post(
            "/api/v1/ml/backtest/walk-forward/runs", json=_payload(), headers=_auth_headers(token_a)
        ).json()

        response = client.delete(
            f"/api/v1/ml/backtest/walk-forward/runs/{created['id']}",
            headers=_auth_headers(token_b),
        )

        assert response.status_code == 403

        # The run must survive the rejected delete attempt -- still retrievable by its owner.
        follow_up = client.get(
            f"/api/v1/ml/backtest/walk-forward/runs/{created['id']}",
            headers=_auth_headers(token_a),
        )
        assert follow_up.status_code == 200

    def test_no_cross_user_data_leakage_in_delete_error_response(self, client, provider):
        provider.set_bars("SECRETCO", _deterministic_bars("SECRETCO"))
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = client.post(
            "/api/v1/ml/backtest/walk-forward/runs",
            json=_payload(symbol="SECRETCO"),
            headers=_auth_headers(token_a),
        ).json()

        response = client.delete(
            f"/api/v1/ml/backtest/walk-forward/runs/{created['id']}",
            headers=_auth_headers(token_b),
        )

        assert response.status_code == 403
        assert "SECRETCO" not in response.text

    def test_deleting_one_run_does_not_affect_others_in_the_users_list(self, client, provider):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))
        token = _register_and_login(client, "user-a@example.com")
        first = client.post(
            "/api/v1/ml/backtest/walk-forward/runs", json=_payload(), headers=_auth_headers(token)
        ).json()
        second = client.post(
            "/api/v1/ml/backtest/walk-forward/runs", json=_payload(), headers=_auth_headers(token)
        ).json()

        client.delete(
            f"/api/v1/ml/backtest/walk-forward/runs/{first['id']}", headers=_auth_headers(token)
        )

        remaining = client.get(
            "/api/v1/ml/backtest/walk-forward/runs", headers=_auth_headers(token)
        ).json()
        assert [r["id"] for r in remaining] == [second["id"]]
