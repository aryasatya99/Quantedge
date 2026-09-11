"""
Infrastructure Implementation: PostgreSQLUserRepository

Implementasi konkret dari UserRepository (domain/repositories/user_repository.py)
menggunakan SQLAlchemy async + PostgreSQL.

Kelas ini adalah SATU-SATUNYA tempat di aplikasi yang menerjemahkan antara:
- User (domain entity, murni Python, tidak tahu database)
- UserModel (ORM model, representasi tabel 'users')

Use case di application layer akan bergantung pada abstract class
UserRepository, BUKAN pada kelas konkret ini secara langsung -- instance
kelas ini akan di-inject lewat dependency injection FastAPI nanti.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.user import User
from app.domain.repositories.user_repository import UserRepository
from app.domain.value_objects.email import Email
from app.infrastructure.database.models import UserModel


class PostgreSQLUserRepository(UserRepository):
    """Implementasi UserRepository menggunakan PostgreSQL via SQLAlchemy async."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, user: User) -> User:
        """
        Menyimpan user baru atau memperbarui user yang sudah ada.

        Menggunakan merge() (bukan add()) agar method ini bekerja untuk
        kasus insert MAUPUN update, tanpa perlu tahu mana yang sedang
        terjadi -- SQLAlchemy akan menentukannya berdasarkan primary key.
        """
        model = self._to_model(user)
        merged_model = await self._session.merge(model)
        await self._session.commit()
        await self._session.refresh(merged_model)
        return self._to_domain(merged_model)

    async def find_by_email(self, email: Email) -> User | None:
        """Mencari user berdasarkan email. Mengembalikan None jika tidak ada."""
        stmt = select(UserModel).where(UserModel.email == str(email))
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def find_by_id(self, user_id: uuid.UUID) -> User | None:
        """Mencari user berdasarkan ID. Mengembalikan None jika tidak ada."""
        stmt = select(UserModel).where(UserModel.id == user_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def exists_by_email(self, email: Email) -> bool:
        """Mengecek apakah sudah ada user terdaftar dengan email tertentu."""
        stmt = select(UserModel.id).where(UserModel.email == str(email))
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    @staticmethod
    def _to_domain(model: UserModel) -> User:
        """Mengonversi ORM model (UserModel) menjadi domain entity (User)."""
        return User(
            id=model.id,
            email=Email(model.email),
            hashed_password=model.hashed_password,
            full_name=model.full_name,
            is_active=model.is_active,
            created_at=model.created_at,
        )

    @staticmethod
    def _to_model(user: User) -> UserModel:
        """Mengonversi domain entity (User) menjadi ORM model (UserModel)."""
        return UserModel(
            id=user.id,
            email=str(user.email),
            hashed_password=user.hashed_password,
            full_name=user.full_name,
            is_active=user.is_active,
            created_at=user.created_at,
        )
