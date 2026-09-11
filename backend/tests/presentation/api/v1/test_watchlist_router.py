"""
Integration Tests: Watchlist Router -- Authorization / IDOR (P1-4)

Pola sama persis dengan test_portfolio_router.py: dua user teregistrasi
& login sungguhan (JWT asli), membuktikan User A tidak bisa
membaca/menghapus watchlist item milik User B, dan sebaliknya.
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.add_watchlist_item import AddWatchlistItemUseCase
from app.application.use_cases.delete_watchlist_item import DeleteWatchlistItemUseCase
from app.application.use_cases.get_watchlist import GetWatchlistUseCase
from app.application.use_cases.login_user import LoginUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from app.main import app
from app.presentation.dependencies.auth_dependencies import get_login_use_case, get_register_use_case
from app.presentation.dependencies.watchlist_dependencies import (
    get_add_watchlist_item_use_case,
    get_delete_watchlist_item_use_case,
    get_watchlist_use_case,
)
from tests.fakes.fake_redis_client import FakeRedisClient
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository
from tests.fakes.fake_watchlist_repository import FakeWatchlistRepository

TTL_SECONDS = 604800


@pytest.fixture
def watchlist_repository() -> FakeWatchlistRepository:
    return FakeWatchlistRepository()


@pytest.fixture
def client(watchlist_repository):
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
    app.dependency_overrides[get_add_watchlist_item_use_case] = lambda: AddWatchlistItemUseCase(
        watchlist_repository
    )
    app.dependency_overrides[get_watchlist_use_case] = lambda: GetWatchlistUseCase(watchlist_repository)
    app.dependency_overrides[get_delete_watchlist_item_use_case] = lambda: DeleteWatchlistItemUseCase(
        watchlist_repository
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


def _add_watchlist_item(client, token: str, symbol: str = "AAPL") -> dict:
    response = client.post(
        "/api/v1/watchlist/items", json={"symbol": symbol}, headers=_auth_headers(token)
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def two_users_with_watchlists(client):
    """User A punya Watchlist A, User B punya Watchlist B."""
    token_a = _register_and_login(client, "wl-user-a@example.com")
    token_b = _register_and_login(client, "wl-user-b@example.com")

    item_a = _add_watchlist_item(client, token_a, symbol="AAPL")
    item_b = _add_watchlist_item(client, token_b, symbol="GOOGL")

    return {
        "token_a": token_a,
        "token_b": token_b,
        "item_a_id": item_a["id"],
        "item_b_id": item_b["id"],
    }


class TestWatchlistOwnerAccess:
    """User A -> Watchlist A (miliknya sendiri): ALLOWED."""

    def test_owner_can_see_own_item_in_list(self, client, two_users_with_watchlists):
        response = client.get(
            "/api/v1/watchlist/items", headers=_auth_headers(two_users_with_watchlists["token_a"])
        )

        assert response.status_code == 200
        item_ids = [item["id"] for item in response.json()]
        assert two_users_with_watchlists["item_a_id"] in item_ids

    def test_owner_can_delete_own_item(self, client, two_users_with_watchlists):
        response = client.delete(
            f"/api/v1/watchlist/items/{two_users_with_watchlists['item_a_id']}",
            headers=_auth_headers(two_users_with_watchlists["token_a"]),
        )

        assert response.status_code == 200


class TestWatchlistCrossUserIsDenied:
    """User A -> Watchlist B (milik user lain): DENIED (403)."""

    def test_non_owner_cannot_delete_item(self, client, two_users_with_watchlists):
        response = client.delete(
            f"/api/v1/watchlist/items/{two_users_with_watchlists['item_b_id']}",
            headers=_auth_headers(two_users_with_watchlists["token_a"]),
        )

        assert response.status_code == 403

    def test_denied_delete_does_not_actually_remove_victim_item(self, client, two_users_with_watchlists):
        client.delete(
            f"/api/v1/watchlist/items/{two_users_with_watchlists['item_b_id']}",
            headers=_auth_headers(two_users_with_watchlists["token_a"]),
        )

        victim_items = client.get(
            "/api/v1/watchlist/items", headers=_auth_headers(two_users_with_watchlists["token_b"])
        ).json()

        assert len(victim_items) == 1
        assert victim_items[0]["id"] == two_users_with_watchlists["item_b_id"]

    def test_inverse_non_owner_cannot_delete_item(self, client, two_users_with_watchlists):
        """Test invers: User B -> Watchlist A juga harus DENIED."""
        response = client.delete(
            f"/api/v1/watchlist/items/{two_users_with_watchlists['item_a_id']}",
            headers=_auth_headers(two_users_with_watchlists["token_b"]),
        )

        assert response.status_code == 403


class TestWatchlistCollectionIsolation:
    """GET /watchlist/items HARUS hanya mengembalikan milik user yang login."""

    def test_get_watchlist_only_returns_own_items(self, client, two_users_with_watchlists):
        items_a = client.get(
            "/api/v1/watchlist/items", headers=_auth_headers(two_users_with_watchlists["token_a"])
        ).json()
        items_b = client.get(
            "/api/v1/watchlist/items", headers=_auth_headers(two_users_with_watchlists["token_b"])
        ).json()

        assert len(items_a) == 1
        assert items_a[0]["id"] == two_users_with_watchlists["item_a_id"]
        assert items_a[0]["symbol"] == "AAPL"

        assert len(items_b) == 1
        assert items_b[0]["id"] == two_users_with_watchlists["item_b_id"]
        assert items_b[0]["symbol"] == "GOOGL"

        assert two_users_with_watchlists["item_b_id"] not in [i["id"] for i in items_a]
        assert two_users_with_watchlists["item_a_id"] not in [i["id"] for i in items_b]

    def test_get_watchlist_with_many_users_never_leaks_across_users(self, client):
        tokens = []
        for i in range(3):
            token = _register_and_login(client, f"wl-scale-user-{i}@example.com")
            _add_watchlist_item(client, token, symbol=f"SYM{i}")
            tokens.append(token)

        for i, token in enumerate(tokens):
            items = client.get("/api/v1/watchlist/items", headers=_auth_headers(token)).json()
            assert len(items) == 1
            assert items[0]["symbol"] == f"SYM{i}"


class TestWatchlistNotFoundVsUnauthorized:
    """Perilaku status code existing (404 tidak ada, 403 bukan milik) TIDAK diubah P1-4."""

    def test_nonexistent_item_returns_404_not_403(self, client, two_users_with_watchlists):
        response = client.delete(
            f"/api/v1/watchlist/items/{uuid.uuid4()}",
            headers=_auth_headers(two_users_with_watchlists["token_a"]),
        )

        assert response.status_code == 404

    def test_unauthenticated_request_is_rejected_before_reaching_ownership_check(self, client):
        response = client.delete(f"/api/v1/watchlist/items/{uuid.uuid4()}")

        assert response.status_code in (401, 403)
