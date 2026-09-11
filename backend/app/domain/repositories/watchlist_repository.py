"""
Repository Interface: WatchlistRepository
"""

import uuid
from abc import ABC, abstractmethod

from app.domain.entities.watchlist_item import WatchlistItem


class WatchlistRepository(ABC):
    """Kontrak abstrak untuk operasi persistence terkait WatchlistItem."""

    @abstractmethod
    async def save(self, item: WatchlistItem) -> WatchlistItem:
        raise NotImplementedError

    @abstractmethod
    async def find_all_by_user(self, user_id: uuid.UUID) -> list[WatchlistItem]:
        raise NotImplementedError

    @abstractmethod
    async def exists_by_user_and_symbol(self, user_id: uuid.UUID, symbol: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def delete(self, item_id: uuid.UUID) -> None:
        raise NotImplementedError

    @abstractmethod
    async def find_by_id(self, item_id: uuid.UUID) -> WatchlistItem | None:
        raise NotImplementedError
