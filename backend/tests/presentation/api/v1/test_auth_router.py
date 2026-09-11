"""
Integration Tests: Auth Router (register/login/refresh/logout)

Menguji endpoint HTTP end-to-end lewat FastAPI TestClient, dengan
dependency use case di-override memakai fake repository in-memory --
TANPA memerlukan PostgreSQL/Redis sungguhan. Fokus pada bagaimana
router menerjemahkan domain exception menjadi status code HTTP yang
benar, karena itu tidak tercakup oleh unit test use case murni.
"""

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.login_user import LoginUseCase
from app.core.config import get_settings
from app.application.use_cases.logout_user import LogoutUseCase
from app.application.use_cases.refresh_token import RefreshTokenUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.application.use_cases.request_password_reset import RequestPasswordResetUseCase
from app.application.use_cases.reset_password import ResetPasswordUseCase
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from app.main import app
from app.presentation.dependencies.auth_dependencies import (
    get_login_use_case,
    get_logout_use_case,
    get_refresh_token_use_case,
    get_register_use_case,
    get_request_password_reset_use_case,
    get_reset_password_use_case,
)
from tests.fakes.fake_email_repository import FakeEmailRepository
from tests.fakes.fake_redis_client import FakeRedisClient
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository

TTL_SECONDS = 604800
settings = get_settings()


@pytest.fixture
def email_repository() -> FakeEmailRepository:
    return FakeEmailRepository()


@pytest.fixture
def reset_redis_client() -> FakeRedisClient:
    return FakeRedisClient()


@pytest.fixture
def client(email_repository, reset_redis_client):
    user_repository = FakeUserRepository()
    refresh_token_repository = FakeRefreshTokenRepository()
    password_hasher = PasswordHasher()
    jwt_handler = JWTHandler()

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
    app.dependency_overrides[get_refresh_token_use_case] = lambda: RefreshTokenUseCase(
        user_repository=user_repository,
        refresh_token_repository=refresh_token_repository,
        jwt_handler=jwt_handler,
        refresh_token_ttl_seconds=TTL_SECONDS,
    )
    app.dependency_overrides[get_logout_use_case] = lambda: LogoutUseCase(
        refresh_token_repository=refresh_token_repository,
        jwt_handler=jwt_handler,
    )
    app.dependency_overrides[get_request_password_reset_use_case] = lambda: RequestPasswordResetUseCase(
        user_repository=user_repository,
        redis_client=reset_redis_client,
        email_repository=email_repository,
    )
    app.dependency_overrides[get_reset_password_use_case] = lambda: ResetPasswordUseCase(
        user_repository=user_repository,
        password_hasher=password_hasher,
        redis_client=reset_redis_client,
    )
    # P1-3: rate limiter juga membaca Redis langsung lewat get_redis_client
    # di router (bukan cuma lewat use case) -- WAJIB di-override juga,
    # kalau tidak test ini akan mencoba konek ke Redis sungguhan.
    app.dependency_overrides[get_redis_client] = lambda: reset_redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestRegisterEndpoint:
    def test_register_returns_201_with_token_pair(self, client):
        response = client.post(
            "/api/v1/auth/register",
            json={"email": "new@example.com", "password": "Str0ngPassw0rd!", "full_name": "New User"},
        )

        assert response.status_code == 201
        body = response.json()
        assert body["email"] == "new@example.com"
        assert body["access_token"]
        assert body["refresh_token"]

    def test_register_duplicate_email_returns_409(self, client):
        payload = {"email": "dup@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"}
        client.post("/api/v1/auth/register", json=payload)

        response = client.post("/api/v1/auth/register", json=payload)

        assert response.status_code == 409


class TestLoginEndpoint:
    def test_login_with_correct_credentials_returns_200(self, client):
        client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )

        response = client.post(
            "/api/v1/auth/login", json={"email": "user@example.com", "password": "Str0ngPassw0rd!"}
        )

        assert response.status_code == 200
        assert response.json()["access_token"]

    def test_login_with_wrong_password_returns_401(self, client):
        client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )

        response = client.post(
            "/api/v1/auth/login", json={"email": "user@example.com", "password": "wrong-password"}
        )

        assert response.status_code == 401

    def test_login_with_unknown_email_returns_401(self, client):
        response = client.post(
            "/api/v1/auth/login", json={"email": "nobody@example.com", "password": "whatever123"}
        )

        assert response.status_code == 401


class TestRefreshEndpoint:
    def test_refresh_with_valid_token_returns_new_pair(self, client):
        register_response = client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )
        refresh_token = register_response.json()["refresh_token"]

        response = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})

        assert response.status_code == 200
        assert response.json()["access_token"]

    def test_refresh_with_invalid_token_returns_401(self, client):
        response = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-real-token"})

        assert response.status_code == 401

    def test_refresh_token_cannot_be_reused_after_rotation(self, client):
        register_response = client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )
        refresh_token = register_response.json()["refresh_token"]
        client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})

        response = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})

        assert response.status_code == 401


class TestLogoutEndpoint:
    def test_logout_with_valid_token_returns_200(self, client):
        register_response = client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )
        refresh_token = register_response.json()["refresh_token"]

        response = client.post("/api/v1/auth/logout", json={"refresh_token": refresh_token})

        assert response.status_code == 200

    def test_logged_out_refresh_token_can_no_longer_be_used(self, client):
        register_response = client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )
        refresh_token = register_response.json()["refresh_token"]
        client.post("/api/v1/auth/logout", json={"refresh_token": refresh_token})

        response = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})

        assert response.status_code == 401


class TestForgotPasswordEndpoint:
    """
    P0 security fix: /auth/forgot-password TIDAK PERNAH mengembalikan
    reset_token lewat response, dan response harus identik terlepas dari
    apakah email terdaftar atau tidak (anti user-enumeration).
    """

    def test_registered_email_returns_generic_message(self, client):
        client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )

        response = client.post("/api/v1/auth/forgot-password", json={"email": "user@example.com"})

        assert response.status_code == 200
        assert "message" in response.json()

    def test_unknown_email_returns_identical_generic_response(self, client):
        client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )

        registered_response = client.post(
            "/api/v1/auth/forgot-password", json={"email": "user@example.com"}
        )
        unknown_response = client.post(
            "/api/v1/auth/forgot-password", json={"email": "nobody@example.com"}
        )

        assert registered_response.status_code == unknown_response.status_code == 200
        assert registered_response.json() == unknown_response.json()

    def test_response_does_not_contain_reset_token(self, client):
        client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )

        response = client.post("/api/v1/auth/forgot-password", json={"email": "user@example.com"})

        body = response.json()
        assert "reset_token" not in body
        assert "token" not in body

    def test_fake_email_service_receives_token_for_registered_user(self, client, email_repository):
        client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )

        client.post("/api/v1/auth/forgot-password", json={"email": "user@example.com"})

        assert email_repository.last_token_for("user@example.com") is not None

    def test_no_email_sent_for_unknown_address(self, client, email_repository):
        client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})

        assert email_repository.sent_emails == []


class TestResetPasswordEndpoint:
    def test_token_from_email_service_resets_password_successfully(self, client, email_repository):
        client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "OldPassw0rd!", "full_name": "User"},
        )
        client.post("/api/v1/auth/forgot-password", json={"email": "user@example.com"})
        token = email_repository.last_token_for("user@example.com")

        response = client.post(
            "/api/v1/auth/reset-password",
            json={"reset_token": token, "new_password": "NewPassw0rd!"},
        )

        assert response.status_code == 200

    def test_can_login_with_new_password_after_reset(self, client, email_repository):
        client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "OldPassw0rd!", "full_name": "User"},
        )
        client.post("/api/v1/auth/forgot-password", json={"email": "user@example.com"})
        token = email_repository.last_token_for("user@example.com")
        client.post(
            "/api/v1/auth/reset-password",
            json={"reset_token": token, "new_password": "NewPassw0rd!"},
        )

        old_password_login = client.post(
            "/api/v1/auth/login", json={"email": "user@example.com", "password": "OldPassw0rd!"}
        )
        new_password_login = client.post(
            "/api/v1/auth/login", json={"email": "user@example.com", "password": "NewPassw0rd!"}
        )

        assert old_password_login.status_code == 401
        assert new_password_login.status_code == 200

    def test_expired_token_is_rejected(self, client, email_repository, reset_redis_client):
        client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "OldPassw0rd!", "full_name": "User"},
        )
        client.post("/api/v1/auth/forgot-password", json={"email": "user@example.com"})
        token = email_repository.last_token_for("user@example.com")
        reset_redis_client.expire_now(f"password_reset_token:{token}")

        response = client.post(
            "/api/v1/auth/reset-password",
            json={"reset_token": token, "new_password": "NewPassw0rd!"},
        )

        assert response.status_code == 400

    def test_garbage_token_is_rejected(self, client):
        response = client.post(
            "/api/v1/auth/reset-password",
            json={"reset_token": "not-a-real-token", "new_password": "NewPassw0rd!"},
        )

        assert response.status_code == 400


class TestLoginRateLimit:
    """
    [P1-3] Key: (IP, email) -- 5 percobaan / 5 menit (default). Counter
    naik untuk SETIAP percobaan (berhasil maupun gagal), lihat dokumentasi
    kebijakan di rate_limit_dependencies.py.
    """

    def _register(self, client, email="ratelimit-login@example.com", password="Str0ngPassw0rd!"):
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "full_name": "User"},
        )
        return email, password

    def test_requests_under_limit_succeed_normally(self, client):
        email, _password = self._register(client)

        for _ in range(settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS):
            response = client.post(
                "/api/v1/auth/login", json={"email": email, "password": "wrong-password"}
            )
            assert response.status_code == 401

    def test_request_after_limit_is_rejected_with_429(self, client):
        email, _password = self._register(client)

        for _ in range(settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS):
            client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})

        response = client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})

        assert response.status_code == 429

    def test_retry_after_header_present_and_correct_when_blocked(self, client):
        email, _password = self._register(client)
        for _ in range(settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS):
            client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})

        response = client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})

        assert "Retry-After" in response.headers
        assert int(response.headers["Retry-After"]) == settings.RATE_LIMIT_LOGIN_WINDOW_SECONDS

    def test_window_expiry_restores_ability_to_login(self, client, reset_redis_client):
        email, password = self._register(client)
        for _ in range(settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS):
            client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})
        blocked = client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})
        assert blocked.status_code == 429

        reset_redis_client.expire_now(f"ratelimit:login:testclient:{email}")

        response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert response.status_code == 200

    def test_different_email_not_blocked_by_other_identifiers_limit(self, client):
        email_a, _ = self._register(client, email="ratelimit-user-a@example.com")
        email_b, password_b = self._register(client, email="ratelimit-user-b@example.com")

        for _ in range(settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS + 1):
            client.post("/api/v1/auth/login", json={"email": email_a, "password": "wrong-password"})

        response_b = client.post("/api/v1/auth/login", json={"email": email_b, "password": password_b})

        assert response_b.status_code == 200

    def test_successful_logins_also_count_towards_limit(self, client):
        email, password = self._register(client)

        for _ in range(settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS):
            response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
            assert response.status_code == 200

        blocked = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert blocked.status_code == 429


class TestRegisterRateLimit:
    """[P1-3] Key: IP saja -- 10 percobaan / jam (default)."""

    def test_normal_requests_under_limit_succeed(self, client):
        for i in range(settings.RATE_LIMIT_REGISTER_MAX_ATTEMPTS - 1):
            response = client.post(
                "/api/v1/auth/register",
                json={
                    "email": f"reg-normal-{i}@example.com",
                    "password": "Str0ngPassw0rd!",
                    "full_name": "User",
                },
            )
            assert response.status_code == 201

    def test_limit_reached_returns_429_with_consistent_response(self, client):
        for i in range(settings.RATE_LIMIT_REGISTER_MAX_ATTEMPTS):
            client.post(
                "/api/v1/auth/register",
                json={
                    "email": f"reg-limit-{i}@example.com",
                    "password": "Str0ngPassw0rd!",
                    "full_name": "User",
                },
            )

        response = client.post(
            "/api/v1/auth/register",
            json={"email": "reg-one-more@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )

        assert response.status_code == 429
        assert "detail" in response.json()
        assert "Retry-After" in response.headers


class TestForgotPasswordRateLimit:
    """
    [P1-3] Dua lapis: (IP, email) 3/15menit dan IP-saja 10/15menit.
    WAJIB tetap generik & tidak ada reset_token, bahkan saat kena limit.
    """

    def test_registered_email_still_generic_when_under_limit(self, client):
        client.post(
            "/api/v1/auth/register",
            json={"email": "fp-generic@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )
        response = client.post("/api/v1/auth/forgot-password", json={"email": "fp-generic@example.com"})

        assert response.status_code == 200
        assert "reset_token" not in response.json()

    def test_limit_reached_for_registered_email(self, client):
        client.post(
            "/api/v1/auth/register",
            json={"email": "fp-limit@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )
        for _ in range(settings.RATE_LIMIT_FORGOT_PASSWORD_MAX_ATTEMPTS):
            client.post("/api/v1/auth/forgot-password", json={"email": "fp-limit@example.com"})

        response = client.post("/api/v1/auth/forgot-password", json={"email": "fp-limit@example.com"})

        assert response.status_code == 429

    def test_limit_reached_for_unknown_email_identically(self, client):
        for _ in range(settings.RATE_LIMIT_FORGOT_PASSWORD_MAX_ATTEMPTS):
            client.post("/api/v1/auth/forgot-password", json={"email": "fp-unknown-limit@example.com"})

        response = client.post(
            "/api/v1/auth/forgot-password", json={"email": "fp-unknown-limit@example.com"}
        )

        assert response.status_code == 429

    def test_rate_limited_response_leaks_no_new_enumeration_signal(self, client):
        """
        Response 429 untuk email terdaftar dan tidak terdaftar HARUS
        identik -- rate limiter tidak boleh membuka celah enumeration baru
        yang baru saja ditutup P0-1.
        """
        client.post(
            "/api/v1/auth/register",
            json={"email": "fp-enum@example.com", "password": "Str0ngPassw0rd!", "full_name": "User"},
        )
        for _ in range(settings.RATE_LIMIT_FORGOT_PASSWORD_MAX_ATTEMPTS + 1):
            registered_response = client.post(
                "/api/v1/auth/forgot-password", json={"email": "fp-enum@example.com"}
            )
        for _ in range(settings.RATE_LIMIT_FORGOT_PASSWORD_MAX_ATTEMPTS + 1):
            unknown_response = client.post(
                "/api/v1/auth/forgot-password", json={"email": "fp-enum-unknown@example.com"}
            )

        assert registered_response.status_code == unknown_response.status_code == 429
        assert "reset_token" not in registered_response.json()
        assert "reset_token" not in unknown_response.json()


class TestResetPasswordRateLimit:
    """[P1-3] Key: IP saja -- 10 percobaan / 15 menit (default)."""

    def test_valid_token_works_before_limit_reached(self, client, email_repository):
        client.post(
            "/api/v1/auth/register",
            json={"email": "rp-ratelimit@example.com", "password": "OldPassw0rd!", "full_name": "User"},
        )
        client.post("/api/v1/auth/forgot-password", json={"email": "rp-ratelimit@example.com"})
        token = email_repository.last_token_for("rp-ratelimit@example.com")

        response = client.post(
            "/api/v1/auth/reset-password",
            json={"reset_token": token, "new_password": "NewPassw0rd!"},
        )

        assert response.status_code == 200

    def test_invalid_token_attempts_still_count_and_limit_is_enforced(self, client):
        """Token invalid TIDAK membuka bypass terhadap limiter -- tetap ikut menghabiskan kuota."""
        for i in range(settings.RATE_LIMIT_RESET_PASSWORD_MAX_ATTEMPTS):
            response = client.post(
                "/api/v1/auth/reset-password",
                json={"reset_token": f"garbage-{i}", "new_password": "NewPassw0rd!"},
            )
            assert response.status_code == 400

        blocked = client.post(
            "/api/v1/auth/reset-password",
            json={"reset_token": "garbage-final", "new_password": "NewPassw0rd!"},
        )

        assert blocked.status_code == 429
