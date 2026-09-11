"""
Unit Tests: LoginUseCase

Selain alur happy-path, memverifikasi bahwa error untuk email tidak
ditemukan dan password salah SENGAJA disamakan (InvalidCredentialsError
generik) -- ini praktik keamanan mencegah user enumeration attack.
"""

import pytest

from app.application.dto.auth_dto import LoginInput, RegisterUserInput
from app.application.use_cases.login_user import LoginUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.domain.exceptions.domain_exceptions import InvalidCredentialsError
from app.domain.value_objects.email import Email
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository

REGISTERED_EMAIL = "existing@example.com"
REGISTERED_PASSWORD = "Str0ngPassw0rd!"


@pytest.fixture
def user_repository() -> FakeUserRepository:
    return FakeUserRepository()


@pytest.fixture
def refresh_token_repository() -> FakeRefreshTokenRepository:
    return FakeRefreshTokenRepository()


@pytest.fixture
async def use_case(user_repository, refresh_token_repository) -> LoginUseCase:
    register_use_case = RegisterUserUseCase(
        user_repository=user_repository,
        refresh_token_repository=refresh_token_repository,
        password_hasher=PasswordHasher(),
        jwt_handler=JWTHandler(),
        refresh_token_ttl_seconds=604800,
    )
    await register_use_case.execute(
        RegisterUserInput(email=REGISTERED_EMAIL, password=REGISTERED_PASSWORD, full_name="Existing User")
    )

    return LoginUseCase(
        user_repository=user_repository,
        refresh_token_repository=refresh_token_repository,
        password_hasher=PasswordHasher(),
        jwt_handler=JWTHandler(),
        refresh_token_ttl_seconds=604800,
    )


class TestLoginSuccess:
    async def test_returns_token_pair_for_correct_credentials(self, use_case):
        result = await use_case.execute(LoginInput(email=REGISTERED_EMAIL, password=REGISTERED_PASSWORD))

        assert result.email == REGISTERED_EMAIL
        assert result.access_token
        assert result.refresh_token


class TestLoginFailure:
    async def test_raises_invalid_credentials_for_unknown_email(self, use_case):
        with pytest.raises(InvalidCredentialsError):
            await use_case.execute(LoginInput(email="nobody@example.com", password=REGISTERED_PASSWORD))

    async def test_raises_invalid_credentials_for_wrong_password(self, use_case):
        with pytest.raises(InvalidCredentialsError):
            await use_case.execute(LoginInput(email=REGISTERED_EMAIL, password="wrong-password"))

    async def test_unknown_email_and_wrong_password_share_same_error_message(self, use_case):
        """Mencegah user enumeration: pesan error harus identik di kedua kasus."""
        with pytest.raises(InvalidCredentialsError) as unknown_email_exc:
            await use_case.execute(LoginInput(email="nobody@example.com", password=REGISTERED_PASSWORD))

        with pytest.raises(InvalidCredentialsError) as wrong_password_exc:
            await use_case.execute(LoginInput(email=REGISTERED_EMAIL, password="wrong-password"))

        assert str(unknown_email_exc.value) == str(wrong_password_exc.value)

    async def test_raises_invalid_credentials_for_deactivated_user(self, use_case, user_repository):
        user = await user_repository.find_by_email(Email(REGISTERED_EMAIL))
        user.deactivate()
        await user_repository.save(user)

        with pytest.raises(InvalidCredentialsError):
            await use_case.execute(LoginInput(email=REGISTERED_EMAIL, password=REGISTERED_PASSWORD))
