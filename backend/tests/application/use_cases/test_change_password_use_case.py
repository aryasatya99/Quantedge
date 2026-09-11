"""
Unit Tests: ChangePasswordUseCase
"""

import uuid

import pytest

from app.application.dto.change_password_dto import ChangePasswordInput
from app.application.use_cases.change_password import ChangePasswordUseCase
from app.domain.entities.user import User
from app.domain.exceptions.domain_exceptions import InvalidCredentialsError, UserNotFoundError
from app.domain.value_objects.email import Email
from app.infrastructure.security.password_hasher import PasswordHasher
from tests.fakes.fake_user_repository import FakeUserRepository

CURRENT_PASSWORD = "OldPassw0rd!"


@pytest.fixture
def password_hasher() -> PasswordHasher:
    return PasswordHasher()


@pytest.fixture
def user_repository() -> FakeUserRepository:
    return FakeUserRepository()


@pytest.fixture
async def existing_user(user_repository, password_hasher) -> User:
    user = User.create_new(
        email=Email("user@example.com"),
        hashed_password=password_hasher.hash(CURRENT_PASSWORD),
        full_name="User",
    )
    return await user_repository.save(user)


@pytest.fixture
def use_case(user_repository, password_hasher) -> ChangePasswordUseCase:
    return ChangePasswordUseCase(user_repository=user_repository, password_hasher=password_hasher)


class TestChangePasswordSuccess:
    async def test_updates_password_hash(self, use_case, existing_user, user_repository, password_hasher):
        await use_case.execute(
            ChangePasswordInput(
                user_id=existing_user.id, current_password=CURRENT_PASSWORD, new_password="NewPassw0rd!"
            )
        )

        updated_user = await user_repository.find_by_id(existing_user.id)
        assert password_hasher.verify("NewPassw0rd!", updated_user.hashed_password)
        assert not password_hasher.verify(CURRENT_PASSWORD, updated_user.hashed_password)


class TestChangePasswordFailure:
    async def test_raises_when_current_password_is_wrong(self, use_case, existing_user):
        with pytest.raises(InvalidCredentialsError):
            await use_case.execute(
                ChangePasswordInput(
                    user_id=existing_user.id, current_password="wrong-password", new_password="NewPassw0rd!"
                )
            )

    async def test_raises_when_user_does_not_exist(self, use_case):
        with pytest.raises(UserNotFoundError):
            await use_case.execute(
                ChangePasswordInput(
                    user_id=uuid.uuid4(), current_password=CURRENT_PASSWORD, new_password="NewPassw0rd!"
                )
            )
