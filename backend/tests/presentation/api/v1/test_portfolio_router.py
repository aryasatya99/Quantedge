"""
Integration Tests: Portfolio Router -- Authorization / IDOR (P1-4)

Membuktikan (bukan berasumsi) bahwa User A tidak bisa membaca/mengubah/
menghapus holding milik User B, dan sebaliknya -- lewat HTTP end-to-end
dengan DUA user yang benar-benar teregistrasi & login (JWT sungguhan
dari JWTHandler asli, bukan token palsu), memakai FakeHoldingRepository
in-memory (TANPA PostgreSQL) untuk isolasi test standar project ini.

Pola "JWT User A + object User B" adalah inti dari test IDOR ini --
bukan sekadar memanggil use case secara langsung (yang tidak menguji
alur autentikasi/otorisasi HTTP sungguhan).
"""

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.add_holding import AddHoldingUseCase
from app.application.use_cases.delete_holding import DeleteHoldingUseCase
from app.application.use_cases.get_portfolio import GetPortfolioUseCase
from app.application.use_cases.login_user import LoginUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.application.use_cases.update_holding import UpdateHoldingUseCase
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from app.main import app
from app.presentation.dependencies.auth_dependencies import get_login_use_case, get_register_use_case
from app.presentation.dependencies.portfolio_dependencies import (
    get_add_holding_use_case,
    get_delete_holding_use_case,
    get_portfolio_use_case,
    get_update_holding_use_case,
)
from tests.fakes.fake_holding_repository import FakeHoldingRepository
from tests.fakes.fake_redis_client import FakeRedisClient
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository

TTL_SECONDS = 604800


@pytest.fixture
def holding_repository() -> FakeHoldingRepository:
    return FakeHoldingRepository()


@pytest.fixture
def client(holding_repository):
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
    app.dependency_overrides[get_portfolio_use_case] = lambda: GetPortfolioUseCase(holding_repository)
    app.dependency_overrides[get_update_holding_use_case] = lambda: UpdateHoldingUseCase(
        holding_repository
    )
    app.dependency_overrides[get_delete_holding_use_case] = lambda: DeleteHoldingUseCase(
        holding_repository
    )
    # P1-3: rate limiter di /auth/register & /auth/login membaca Redis
    # langsung lewat get_redis_client -- wajib di-override juga.
    app.dependency_overrides[get_redis_client] = lambda: redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def _register_and_login(client, email: str) -> str:
    """Registrasi + kembalikan access_token asli (JWT sungguhan) untuk `email`."""
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Str0ngPassw0rd!", "full_name": "Test User"},
    )
    return response.json()["access_token"]


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _add_holding(client, token: str, symbol: str = "AAPL") -> dict:
    response = client.post(
        "/api/v1/portfolio/holdings",
        json={"symbol": symbol, "quantity": "10", "average_buy_price": "100"},
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def two_users_with_holdings(client):
    """
    Menyiapkan skenario standar: User A punya Holding A, User B punya
    Holding B -- persis seperti skenario di brief task.
    """
    token_a = _register_and_login(client, "user-a@example.com")
    token_b = _register_and_login(client, "user-b@example.com")

    holding_a = _add_holding(client, token_a, symbol="AAPL")
    holding_b = _add_holding(client, token_b, symbol="GOOGL")

    return {
        "token_a": token_a,
        "token_b": token_b,
        "holding_a_id": holding_a["id"],
        "holding_b_id": holding_b["id"],
    }


class TestHoldingOwnerAccess:
    """User A -> Holding A (miliknya sendiri): semua operasi ALLOWED."""

    def test_owner_can_update_own_holding(self, client, two_users_with_holdings):
        response = client.put(
            f"/api/v1/portfolio/holdings/{two_users_with_holdings['holding_a_id']}",
            json={"quantity": "20", "average_buy_price": "150"},
            headers=_auth_headers(two_users_with_holdings["token_a"]),
        )

        assert response.status_code == 200
        assert response.json()["quantity"] == "20.00000000" or response.json()["quantity"] == "20"

    def test_owner_can_delete_own_holding(self, client, two_users_with_holdings):
        response = client.delete(
            f"/api/v1/portfolio/holdings/{two_users_with_holdings['holding_a_id']}",
            headers=_auth_headers(two_users_with_holdings["token_a"]),
        )

        assert response.status_code == 200


class TestHoldingCrossUserIsDenied:
    """User A -> Holding B (milik user lain): semua operasi DENIED (403)."""

    def test_non_owner_cannot_update_holding(self, client, two_users_with_holdings):
        response = client.put(
            f"/api/v1/portfolio/holdings/{two_users_with_holdings['holding_b_id']}",
            json={"quantity": "999", "average_buy_price": "1"},
            headers=_auth_headers(two_users_with_holdings["token_a"]),
        )

        assert response.status_code == 403

    def test_non_owner_cannot_delete_holding(self, client, two_users_with_holdings):
        response = client.delete(
            f"/api/v1/portfolio/holdings/{two_users_with_holdings['holding_b_id']}",
            headers=_auth_headers(two_users_with_holdings["token_a"]),
        )

        assert response.status_code == 403

    def test_denied_update_does_not_actually_modify_victim_holding(self, client, two_users_with_holdings):
        """Memastikan percobaan IDOR yang ditolak TIDAK diam-diam tetap mengubah data korban."""
        client.put(
            f"/api/v1/portfolio/holdings/{two_users_with_holdings['holding_b_id']}",
            json={"quantity": "999", "average_buy_price": "1"},
            headers=_auth_headers(two_users_with_holdings["token_a"]),
        )

        victim_holdings = client.get(
            "/api/v1/portfolio/holdings", headers=_auth_headers(two_users_with_holdings["token_b"])
        ).json()

        assert victim_holdings[0]["quantity"] == "10.00000000" or victim_holdings[0]["quantity"] == "10"

    def test_denied_delete_does_not_actually_remove_victim_holding(self, client, two_users_with_holdings):
        client.delete(
            f"/api/v1/portfolio/holdings/{two_users_with_holdings['holding_b_id']}",
            headers=_auth_headers(two_users_with_holdings["token_a"]),
        )

        victim_holdings = client.get(
            "/api/v1/portfolio/holdings", headers=_auth_headers(two_users_with_holdings["token_b"])
        ).json()

        assert len(victim_holdings) == 1

    def test_inverse_non_owner_cannot_update_holding(self, client, two_users_with_holdings):
        """Test invers: User B -> Holding A juga harus DENIED (bukan cuma satu arah)."""
        response = client.put(
            f"/api/v1/portfolio/holdings/{two_users_with_holdings['holding_a_id']}",
            json={"quantity": "999", "average_buy_price": "1"},
            headers=_auth_headers(two_users_with_holdings["token_b"]),
        )

        assert response.status_code == 403

    def test_inverse_non_owner_cannot_delete_holding(self, client, two_users_with_holdings):
        response = client.delete(
            f"/api/v1/portfolio/holdings/{two_users_with_holdings['holding_a_id']}",
            headers=_auth_headers(two_users_with_holdings["token_b"]),
        )

        assert response.status_code == 403


class TestHoldingCollectionIsolation:
    """GET /portfolio/holdings HARUS hanya mengembalikan milik user yang login."""

    def test_get_holdings_only_returns_own_holdings(self, client, two_users_with_holdings):
        holdings_a = client.get(
            "/api/v1/portfolio/holdings", headers=_auth_headers(two_users_with_holdings["token_a"])
        ).json()
        holdings_b = client.get(
            "/api/v1/portfolio/holdings", headers=_auth_headers(two_users_with_holdings["token_b"])
        ).json()

        assert len(holdings_a) == 1
        assert holdings_a[0]["id"] == two_users_with_holdings["holding_a_id"]
        assert holdings_a[0]["symbol"] == "AAPL"

        assert len(holdings_b) == 1
        assert holdings_b[0]["id"] == two_users_with_holdings["holding_b_id"]
        assert holdings_b[0]["symbol"] == "GOOGL"

        # Tidak ada holding user lain yang "bocor" ke daftar siapa pun.
        assert two_users_with_holdings["holding_b_id"] not in [h["id"] for h in holdings_a]
        assert two_users_with_holdings["holding_a_id"] not in [h["id"] for h in holdings_b]

    def test_get_holdings_with_many_users_never_leaks_across_users(self, client):
        """Skala lebih besar: 3 user, tiap user hanya lihat holding-nya sendiri."""
        tokens = []
        for i in range(3):
            token = _register_and_login(client, f"scale-user-{i}@example.com")
            _add_holding(client, token, symbol=f"SYM{i}")
            tokens.append(token)

        for i, token in enumerate(tokens):
            holdings = client.get("/api/v1/portfolio/holdings", headers=_auth_headers(token)).json()
            assert len(holdings) == 1
            assert holdings[0]["symbol"] == f"SYM{i}"


class TestHoldingNotFoundVsUnauthorized:
    """
    Perilaku status code existing (404 utk tidak ada, 403 utk bukan
    milik) TIDAK diubah oleh P1-4 -- lihat P1-B-2 (item terpisah).
    """

    def test_nonexistent_holding_returns_404_not_403(self, client, two_users_with_holdings):
        import uuid

        response = client.delete(
            f"/api/v1/portfolio/holdings/{uuid.uuid4()}",
            headers=_auth_headers(two_users_with_holdings["token_a"]),
        )

        assert response.status_code == 404

    def test_unauthenticated_request_is_rejected_before_reaching_ownership_check(self, client):
        import uuid

        response = client.delete(f"/api/v1/portfolio/holdings/{uuid.uuid4()}")

        assert response.status_code in (401, 403)
