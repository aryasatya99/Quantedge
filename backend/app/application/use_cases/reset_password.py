"""
Use Case: ResetPasswordUseCase

Memvalidasi reset token dari Redis, dan jika valid, mengganti password
user terkait lalu menghapus token (agar tidak bisa dipakai ulang --
one-time-use token, praktik keamanan standar).
"""

from app.domain.exceptions.domain_exceptions import InvalidTokenError, UserNotFoundError
from app.domain.repositories.user_repository import UserRepository
from app.infrastructure.security.password_hasher import PasswordHasher

_RESET_TOKEN_KEY_PREFIX = "password_reset_token:"


class ResetPasswordUseCase:
    """Use case untuk menyelesaikan alur reset password."""

    def __init__(
        self,
        user_repository: UserRepository,
        password_hasher: PasswordHasher,
        redis_client,
    ) -> None:
        self._user_repository = user_repository
        self._password_hasher = password_hasher
        self._redis = redis_client

    async def execute(self, reset_token: str, new_password: str) -> None:
        key = f"{_RESET_TOKEN_KEY_PREFIX}{reset_token}"
        user_id_str = await self._redis.get(key)

        if user_id_str is None:
            raise InvalidTokenError("Token reset password tidak valid atau sudah kedaluwarsa")

        import uuid
        user = await self._user_repository.find_by_id(uuid.UUID(user_id_str))
        if user is None:
            raise UserNotFoundError("User tidak ditemukan")

        user.hashed_password = self._password_hasher.hash(new_password)
        await self._user_repository.save(user)

        # Hapus token setelah dipakai -- one-time-use, mencegah replay attack.
        await self._redis.delete(key)
