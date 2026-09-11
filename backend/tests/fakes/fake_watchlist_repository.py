"""
Fake Repository: FakeWatchlistRepository

Implementasi in-memory dari WatchlistRepository untuk keperluan unit/
router-level testing, TANPA memerlukan PostgreSQL. Mengikuti pola yang
sama persis dengan FakeHoldingRepository.
"""

import uuid

from app.domain.entities.watchlist_item import WatchlistItem
from app.domain.repositories.watchlist_repository import WatchlistRepository


class FakeWatchlistRepository(WatchlistRepository):
    """Implementasi in-memory WatchlistRepository, khusus untuk testing."""

    def __init__(self) -> None:
        self._storage: dict[uuid.UUID, WatchlistItem] = {}

    async def save(self, item: WatchlistItem) -> WatchlistItem:
        self._storage[item.id] = item
        return item

    async def find_all_by_user(self, user_id: uuid.UUID) -> list[WatchlistItem]:
        return [item for item in self._storage.values() if item.user_id == user_id]

    async def exists_by_user_and_symbol(self, user_id: uuid.UUID, symbol: str) -> bool:
        return any(
            item.user_id == user_id and str(item.symbol) == symbol
            for item in self._storage.values()
        )

    async def delete(self, item_id: uuid.UUID) -> None:
        self._storage.pop(item_id, None)

    async def find_by_id(self, item_id: uuid.UUID) -> WatchlistItem | None:
        return self._storage.get(item_id)
