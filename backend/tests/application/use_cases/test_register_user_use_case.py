"""
Unit Tests: RegisterUserUseCase
"""

import pytest

from app.application.dto.auth_dto import RegisterUserInput
from app.application.use_cases.register_user import RegisterUserUseCase
from app.domain.exceptions.domain_exceptions import UserAlreadyExistsError
from app.domain.value_objects.email import Email
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_user_repository import FakeUserRepository


@pytest.fixture
def user_repository() -> FakeUserRepository:
    return FakeUserRepository()


@pytest.fixture
def refresh_token_repository() -> FakeRefreshTokenRepository:
    return FakeRefreshTokenRepository()


@pytest.fixture
def use_case(user_repository, refresh_token_repository) -> RegisterUserUseCase:
    return RegisterUserUseCase(
        user_repository=user_repository,
        refresh_token_repository=refresh_token_repository,
        password_hasher=PasswordHasher(),
        jwt_handler=JWTHandler(),
        refresh_token_ttl_seconds=604800,
    )


class TestRegisterUserSuccess:
    async def test_registers_new_user_and_returns_token_pair(self, use_case):
        result = await use_case.execute(
            RegisterUserInput(email="new@example.com", password="Str0ngPassw0rd!", full_name="New User")
        )

        assert result.email == "new@example.com"
        assert result.full_name == "New User"
        assert result.access_token
        assert result.refresh_token

    async def test_stores_hashed_password_not_plaintext(self, use_case, user_repository):
        await use_case.execute(
            RegisterUserInput(email="new@example.com", password="Str0ngPassw0rd!", full_name="New User")
        )

        saved_user = await user_repository.find_by_email(Email("new@example.com"))
        assert saved_user.hashed_password != "Str0ngPassw0rd!"

    async def test_persists_refresh_token(self, use_case, refresh_token_repository):
        result = await use_case.execute(
            RegisterUserInput(email="new@example.com", password="Str0ngPassw0rd!", full_name="New User")
        )

        jwt_handler = JWTHandler()
        payload = jwt_handler.decode_token(result.refresh_token, expected_type="refresh")
        assert await refresh_token_repository.is_valid(payload["jti"], result.user_id)


class TestRegisterUserDuplicateEmail:
    async def test_raises_when_email_already_registered(self, use_case):
        await use_case.execute(
            RegisterUserInput(email="dup@example.com", password="Str0ngPassw0rd!", full_name="First")
        )

        with pytest.raises(UserAlreadyExistsError):
            await use_case.execute(
                RegisterUserInput(email="dup@example.com", password="AnotherPassw0rd!", full_name="Second")
            )

    async def test_email_matching_is_case_insensitive(self, use_case):
        await use_case.execute(
            RegisterUserInput(email="Dup@Example.com", password="Str0ngPassw0rd!", full_name="First")
        )

        with pytest.raises(UserAlreadyExistsError):
            await use_case.execute(
                RegisterUserInput(email="dup@example.com", password="AnotherPassw0rd!", full_name="Second")
            )
