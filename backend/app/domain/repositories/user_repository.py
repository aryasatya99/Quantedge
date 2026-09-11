"""
Repository Interface: UserRepository
"""

import uuid
from abc import ABC, abstractmethod

from app.domain.entities.user import User
from app.domain.value_objects.email import Email


class UserRepository(ABC):
    """Kontrak abstrak untuk operasi persistence terkait User."""

    @abstractmethod
    async def save(self, user: User) -> User:
        raise NotImplementedError

    @abstractmethod
    async def find_by_email(self, email: Email) -> User | None:
        raise NotImplementedError

    @abstractmethod
    async def find_by_id(self, user_id: uuid.UUID) -> User | None:
        raise NotImplementedError

    @abstractmethod
    async def exists_by_email(self, email: Email) -> bool:
        raise NotImplementedError
