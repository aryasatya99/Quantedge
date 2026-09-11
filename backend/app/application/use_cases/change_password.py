"""
Use Case: ChangePasswordUseCase

Mengorkestrasi alur ganti password: verifikasi password lama benar,
lalu simpan hash password baru.
"""

from app.application.dto.change_password_dto import ChangePasswordInput
from app.domain.exceptions.domain_exceptions import (
    InvalidCredentialsError,
    UserNotFoundError,
)
from app.domain.repositories.user_repository import UserRepository
from app.infrastructure.security.password_hasher import PasswordHasher


class ChangePasswordUseCase:
    """Use case untuk mengganti password user yang sedang login."""

    def __init__(
        self,
        user_repository: UserRepository,
        password_hasher: PasswordHasher,
    ) -> None:
        self._user_repository = user_repository
        self._password_hasher = password_hasher

    async def execute(self, input_data: ChangePasswordInput) -> None:
        user = await self._user_repository.find_by_id(input_data.user_id)
        if user is None:
            raise UserNotFoundError("User tidak ditemukan")

        if not self._password_hasher.verify(input_data.current_password, user.hashed_password):
            raise InvalidCredentialsError("Password saat ini salah")

        new_hashed_password = self._password_hasher.hash(input_data.new_password)
        user.hashed_password = new_hashed_password
        await self._user_repository.save(user)
