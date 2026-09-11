"""
Fake Repository: FakeRefreshTokenRepository

Implementasi in-memory dari RefreshTokenRepository untuk keperluan unit
testing use case auth, TANPA memerlukan Redis sama sekali.
"""

import uuid

from app.domain.repositories.refresh_token_repository import RefreshTokenRepository


class FakeRefreshTokenRepository(RefreshTokenRepository):
    """Implementasi in-memory RefreshTokenRepository, khusus untuk testing."""

    def __init__(self) -> None:
        self._storage: dict[str, uuid.UUID] = {}

    async def store(self, jti: str, user_id: uuid.UUID, ttl_seconds: int) -> None:
        self._storage[jti] = user_id

    async def is_valid(self, jti: str, user_id: uuid.UUID) -> bool:
        return self._storage.get(jti) == user_id

    async def revoke(self, jti: str) -> None:
        self._storage.pop(jti, None)
