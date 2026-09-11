"""
Unit Tests: LogoutUseCase
"""

import pytest

from app.application.dto.auth_dto import RefreshTokenInput, RegisterUserInput
from app.application.use_cases.logout_user import LogoutUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.domain.exceptions.domain_exceptions import InvalidTokenError
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository

TTL_SECONDS = 604800


@pytest.fixture
def refresh_token_repository() -> FakeRefreshTokenRepository:
    return FakeRefreshTokenRepository()


@pytest.fixture
def jwt_handler() -> JWTHandler:
    return JWTHandler()


@pytest.fixture
async def registered_tokens(refresh_token_repository, jwt_handler):
    register_use_case = RegisterUserUseCase(
        user_repository=FakeUserRepository(),
        refresh_token_repository=refresh_token_repository,
        password_hasher=PasswordHasher(),
        jwt_handler=jwt_handler,
        refresh_token_ttl_seconds=TTL_SECONDS,
    )
    return await register_use_case.execute(
        RegisterUserInput(email="user@example.com", password="Str0ngPassw0rd!", full_name="User")
    )


@pytest.fixture
def use_case(refresh_token_repository, jwt_handler) -> LogoutUseCase:
    return LogoutUseCase(refresh_token_repository=refresh_token_repository, jwt_handler=jwt_handler)


class TestLogout:
    async def test_revokes_refresh_token(
        self, use_case, registered_tokens, refresh_token_repository, jwt_handler
    ):
        payload = jwt_handler.decode_token(registered_tokens.refresh_token, expected_type="refresh")

        await use_case.execute(RefreshTokenInput(refresh_token=registered_tokens.refresh_token))

        assert not await refresh_token_repository.is_valid(payload["jti"], registered_tokens.user_id)

    async def test_revoked_token_cannot_be_used_to_logout_again_meaningfully(
        self, use_case, registered_tokens
    ):
        await use_case.execute(RefreshTokenInput(refresh_token=registered_tokens.refresh_token))
        # Revoke kedua terhadap jti yang sama harus tetap idempotent, tidak error.
        await use_case.execute(RefreshTokenInput(refresh_token=registered_tokens.refresh_token))

    async def test_garbage_token_raises_invalid_token_error(self, use_case):
        with pytest.raises(InvalidTokenError):
            await use_case.execute(RefreshTokenInput(refresh_token="not-a-real-token"))

    async def test_access_token_cannot_be_used_to_logout(self, use_case, registered_tokens):
        with pytest.raises(InvalidTokenError):
            await use_case.execute(RefreshTokenInput(refresh_token=registered_tokens.access_token))
