"""
Unit Tests: ResetPasswordUseCase

Menguji alur lengkap: token yang "dikirim" lewat FakeEmailRepository
tetap valid dipakai untuk reset password, token yang sudah kedaluwarsa
(dievict dari Redis) ditolak, dan token bersifat one-time-use (invalid
setelah dipakai sekali).
"""

import pytest

from app.application.dto.auth_dto import RegisterUserInput
from app.application.dto.password_reset_dto import RequestPasswordResetInput
from app.application.use_cases.register_user import RegisterUserUseCase
from app.application.use_cases.request_password_reset import (
    _RESET_TOKEN_KEY_PREFIX,
    RequestPasswordResetUseCase,
)
from app.application.use_cases.reset_password import ResetPasswordUseCase
from app.domain.exceptions.domain_exceptions import InvalidTokenError
from app.domain.value_objects.email import Email
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from tests.fakes.fake_email_repository import FakeEmailRepository
from tests.fakes.fake_redis_client import FakeRedisClient
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository

REGISTERED_EMAIL = "existing@example.com"
OLD_PASSWORD = "Str0ngPassw0rd!"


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
def password_hasher() -> PasswordHasher:
    return PasswordHasher()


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
        RegisterUserInput(email=REGISTERED_EMAIL, password=OLD_PASSWORD, full_name="Existing User")
    )


@pytest.fixture
async def requested_reset_token(registered_user, user_repository, redis_client, email_repository) -> str:
    """Menjalankan alur forgot-password sungguhan, mengambil token dari FakeEmailRepository."""
    request_use_case = RequestPasswordResetUseCase(
        user_repository=user_repository,
        redis_client=redis_client,
        email_repository=email_repository,
    )
    await request_use_case.execute(RequestPasswordResetInput(email=REGISTERED_EMAIL))
    return email_repository.last_token_for(REGISTERED_EMAIL)


@pytest.fixture
def use_case(user_repository, password_hasher, redis_client) -> ResetPasswordUseCase:
    return ResetPasswordUseCase(
        user_repository=user_repository,
        password_hasher=password_hasher,
        redis_client=redis_client,
    )


class TestResetPasswordSuccess:
    async def test_token_from_email_service_resets_password(
        self, use_case, requested_reset_token, user_repository, password_hasher
    ):
        await use_case.execute(reset_token=requested_reset_token, new_password="NewPassw0rd!")

        updated_user = await user_repository.find_by_email(Email(REGISTERED_EMAIL))
        assert password_hasher.verify("NewPassw0rd!", updated_user.hashed_password)
        assert not password_hasher.verify(OLD_PASSWORD, updated_user.hashed_password)

    async def test_token_is_one_time_use(self, use_case, requested_reset_token):
        await use_case.execute(reset_token=requested_reset_token, new_password="NewPassw0rd!")

        with pytest.raises(InvalidTokenError):
            await use_case.execute(reset_token=requested_reset_token, new_password="AnotherPassw0rd!")


class TestResetPasswordFailure:
    async def test_garbage_token_is_rejected(self, use_case):
        with pytest.raises(InvalidTokenError):
            await use_case.execute(reset_token="not-a-real-token", new_password="NewPassw0rd!")

    async def test_expired_token_is_rejected(self, use_case, requested_reset_token, redis_client):
        key = f"{_RESET_TOKEN_KEY_PREFIX}{requested_reset_token}"
        redis_client.expire_now(key)

        with pytest.raises(InvalidTokenError):
            await use_case.execute(reset_token=requested_reset_token, new_password="NewPassw0rd!")
