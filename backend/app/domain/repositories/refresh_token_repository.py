"""
Repository Interface: RefreshTokenRepository

Abstraksi untuk penyimpanan refresh token, mengikuti prinsip yang sama
dengan UserRepository. Implementasi konkretnya (RedisRefreshTokenRepository)
akan dibuat di infrastructure layer.

Dependency Inversion di sini penting: use case Login/Refresh/Logout tidak
boleh tahu bahwa penyimpanan refresh token pakai Redis -- bisa saja nanti
diganti ke database atau penyimpanan lain tanpa mengubah use case sama sekali.
"""

import uuid
from abc import ABC, abstractmethod


class RefreshTokenRepository(ABC):
    """Kontrak abstrak untuk penyimpanan & validasi refresh token."""

    @abstractmethod
    async def store(self, jti: str, user_id: uuid.UUID, ttl_seconds: int) -> None:
        """Menyimpan refresh token (identified by jti) dengan masa berlaku tertentu."""
        raise NotImplementedError

    @abstractmethod
    async def is_valid(self, jti: str, user_id: uuid.UUID) -> bool:
        """Mengecek apakah refresh token (jti) masih valid untuk user tertentu."""
        raise NotImplementedError

    @abstractmethod
    async def revoke(self, jti: str) -> None:
        """Mencabut (menghapus) refresh token, membuatnya tidak valid lagi."""
        raise NotImplementedError
