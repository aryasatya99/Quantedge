"""
Unit Tests: RequestPasswordResetUseCase

Fokus utama: use case ini TIDAK PERNAH mengembalikan reset_token ke
caller (P0 security fix) -- token hanya boleh mengalir lewat
EmailRepository. Juga memverifikasi perilaku identik antara email
terdaftar dan tidak terdaftar (anti user-enumeration), sesuai prinsip
yang sama dengan LoginUseCase.
"""

import pytest

from app.application.dto.auth_dto import RegisterUserInput
from app.application.dto.password_reset_dto import RequestPasswordResetInput
from app.application.use_cases.register_user import RegisterUserUseCase
from app.application.use_cases.request_password_reset import (
    _RESET_TOKEN_KEY_PREFIX,
    _RESET_TOKEN_TTL_MINUTES,
    RequestPasswordResetUseCase,
)
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from tests.fakes.fake_email_repository import FakeEmailRepository
from tests.fakes.fake_redis_client import FakeRedisClient
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository

REGISTERED_EMAIL = "existing@example.com"


@pytest.fixture
def user_repository() -> FakeUserRepository:
    return FakeUserRepository()


@pytest.fixture
def redis_client() -> FakeRedisClient:
    return FakeRedisClient()


@pytest.fixture
def email_repository() -> FakeEmailRepository:
    return FakeEmailRepository()


@pytest.fixture
def use_case(user_repository, redis_client, email_repository) -> RequestPasswordResetUseCase:
    return RequestPasswordResetUseCase(
        user_repository=user_repository,
        redis_client=redis_client,
        email_repository=email_repository,
    )


@pytest.fixture
async def registered_user(user_repository):
    register_use_case = RegisterUserUseCase(
        user_repository=user_repository,
        refresh_token_repository=FakeRefreshTokenRepository(),
        password_hasher=PasswordHasher(),
        jwt_handler=JWTHandler(),
        refresh_token_ttl_seconds=604800,
    )
    return await register_use_case.execute(
        RegisterUserInput(email=REGISTERED_EMAIL, password="Str0ngPassw0rd!", full_name="Existing User")
    )


class TestRequestPasswordResetReturnsNothing:
    async def test_execute_returns_none_for_registered_email(
        self, use_case, registered_user
    ):
        result = await use_case.execute(RequestPasswordResetInput(email=REGISTERED_EMAIL))

        assert result is None

    async def test_execute_returns_none_for_unknown_email(self, use_case):
        result = await use_case.execute(RequestPasswordResetInput(email="nobody@example.com"))

        assert result is None


class TestRequestPasswordResetEmailDelivery:
    async def test_sends_email_with_token_for_registered_user(
        self, use_case, registered_user, email_repository
    ):
        await use_case.execute(RequestPasswordResetInput(email=REGISTERED_EMAIL))

        assert len(email_repository.sent_emails) == 1
        sent = email_repository.sent_emails[0]
        assert sent.to_email == REGISTERED_EMAIL
        assert sent.reset_token
        assert sent.expires_in_minutes == _RESET_TOKEN_TTL_MINUTES

    async def test_does_not_send_email_for_unknown_user(self, use_case, email_repository):
        await use_case.execute(RequestPasswordResetInput(email="nobody@example.com"))

        assert email_repository.sent_emails == []

    async def test_token_sent_to_email_is_stored_in_redis(
        self, use_case, registered_user, email_repository, redis_client
    ):
        await use_case.execute(RequestPasswordResetInput(email=REGISTERED_EMAIL))

        token = email_repository.last_token_for(REGISTERED_EMAIL)
        stored_user_id = await redis_client.get(f"{_RESET_TOKEN_KEY_PREFIX}{token}")
        assert stored_user_id == str(registered_user.user_id)
