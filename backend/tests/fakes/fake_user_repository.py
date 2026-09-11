"""
Fake Repository: FakeUserRepository

Implementasi in-memory dari UserRepository untuk keperluan unit testing
use case auth, TANPA memerlukan PostgreSQL sama sekali.
"""

import uuid

from app.domain.entities.user import User
from app.domain.repositories.user_repository import UserRepository
from app.domain.value_objects.email import Email


class FakeUserRepository(UserRepository):
    """Implementasi in-memory UserRepository, khusus untuk testing."""

    def __init__(self) -> None:
        self._storage: dict[uuid.UUID, User] = {}

    async def save(self, user: User) -> User:
        self._storage[user.id] = user
        return user

    async def find_by_email(self, email: Email) -> User | None:
        for user in self._storage.values():
            if user.email.value == email.value:
                return user
        return None

    async def find_by_id(self, user_id: uuid.UUID) -> User | None:
        return self._storage.get(user_id)

    async def exists_by_email(self, email: Email) -> bool:
        return await self.find_by_email(email) is not None
