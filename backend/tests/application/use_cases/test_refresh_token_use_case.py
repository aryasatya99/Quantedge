"""
Unit Tests: RefreshTokenUseCase

Fokus utama: memverifikasi refresh token rotation -- token lama harus
revoked setelah dipakai sekali (mencegah replay jika token lama dicuri).
"""

import pytest

from app.application.dto.auth_dto import RefreshTokenInput, RegisterUserInput
from app.application.use_cases.refresh_token import RefreshTokenUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.domain.exceptions.domain_exceptions import InvalidTokenError
from app.domain.value_objects.email import Email
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository

TTL_SECONDS = 604800


@pytest.fixture
def user_repository() -> FakeUserRepository:
    return FakeUserRepository()


@pytest.fixture
def refresh_token_repository() -> FakeRefreshTokenRepository:
    return FakeRefreshTokenRepository()


@pytest.fixture
def jwt_handler() -> JWTHandler:
    return JWTHandler()


@pytest.fixture
async def registered_tokens(user_repository, refresh_token_repository, jwt_handler):
    register_use_case = RegisterUserUseCase(
        user_repository=user_repository,
        refresh_token_repository=refresh_token_repository,
        password_hasher=PasswordHasher(),
        jwt_handler=jwt_handler,
        refresh_token_ttl_seconds=TTL_SECONDS,
    )
    return await register_use_case.execute(
        RegisterUserInput(email="user@example.com", password="Str0ngPassw0rd!", full_name="User")
    )


@pytest.fixture
def use_case(user_repository, refresh_token_repository, jwt_handler) -> RefreshTokenUseCase:
    return RefreshTokenUseCase(
        user_repository=user_repository,
        refresh_token_repository=refresh_token_repository,
        jwt_handler=jwt_handler,
        refresh_token_ttl_seconds=TTL_SECONDS,
    )


class TestRefreshTokenSuccess:
    async def test_issues_new_token_pair(self, use_case, registered_tokens):
        result = await use_case.execute(RefreshTokenInput(refresh_token=registered_tokens.refresh_token))

        assert result.access_token
        assert result.refresh_token
        assert result.refresh_token != registered_tokens.refresh_token

    async def test_old_refresh_token_is_revoked_after_use(
        self, use_case, registered_tokens, jwt_handler, refresh_token_repository
    ):
        old_payload = jwt_handler.decode_token(registered_tokens.refresh_token, expected_type="refresh")

        await use_case.execute(RefreshTokenInput(refresh_token=registered_tokens.refresh_token))

        assert not await refresh_token_repository.is_valid(old_payload["jti"], registered_tokens.user_id)

    async def test_reusing_old_refresh_token_fails(self, use_case, registered_tokens):
        await use_case.execute(RefreshTokenInput(refresh_token=registered_tokens.refresh_token))

        with pytest.raises(InvalidTokenError):
            await use_case.execute(RefreshTokenInput(refresh_token=registered_tokens.refresh_token))


class TestRefreshTokenFailure:
    async def test_garbage_token_raises_invalid_token_error(self, use_case):
        with pytest.raises(InvalidTokenError):
            await use_case.execute(RefreshTokenInput(refresh_token="not-a-real-token"))

    async def test_access_token_used_as_refresh_token_is_rejected(self, use_case, registered_tokens, jwt_handler):
        with pytest.raises(InvalidTokenError):
            await use_case.execute(RefreshTokenInput(refresh_token=registered_tokens.access_token))

    async def test_deactivated_user_cannot_refresh(
        self, use_case, registered_tokens, user_repository
    ):
        user = await user_repository.find_by_email(Email("user@example.com"))
        user.deactivate()
        await user_repository.save(user)

        with pytest.raises(InvalidTokenError):
            await use_case.execute(RefreshTokenInput(refresh_token=registered_tokens.refresh_token))
