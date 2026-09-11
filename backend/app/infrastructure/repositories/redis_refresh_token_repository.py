"""
Infrastructure Implementation: RedisRefreshTokenRepository

Implementasi konkret dari RefreshTokenRepository menggunakan Redis.

Key disusun sebagai 'refresh_token:{jti}' dengan value berupa user_id
(sebagai string), dan TTL otomatis diatur oleh Redis saat SET -- artinya
token yang expired akan otomatis terhapus oleh Redis sendiri, tanpa perlu
proses cleanup manual.
"""

import uuid

import redis.asyncio as redis

from app.domain.repositories.refresh_token_repository import RefreshTokenRepository

_KEY_PREFIX = "refresh_token:"


class RedisRefreshTokenRepository(RefreshTokenRepository):
    """Implementasi RefreshTokenRepository menggunakan Redis."""

    def __init__(self, redis_client: redis.Redis) -> None:
        self._redis = redis_client

    async def store(self, jti: str, user_id: uuid.UUID, ttl_seconds: int) -> None:
        """Menyimpan refresh token dengan TTL otomatis di Redis."""
        key = f"{_KEY_PREFIX}{jti}"
        await self._redis.set(key, str(user_id), ex=ttl_seconds)

    async def is_valid(self, jti: str, user_id: uuid.UUID) -> bool:
        """Mengecek apakah refresh token masih ada di Redis DAN cocok dengan user_id."""
        key = f"{_KEY_PREFIX}{jti}"
        stored_user_id = await self._redis.get(key)
        if stored_user_id is None:
            return False
        return stored_user_id == str(user_id)

    async def revoke(self, jti: str) -> None:
        """Menghapus refresh token dari Redis, membuatnya langsung tidak valid."""
        key = f"{_KEY_PREFIX}{jti}"
        await self._redis.delete(key)
