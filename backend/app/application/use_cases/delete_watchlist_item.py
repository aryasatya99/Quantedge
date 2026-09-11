"""
Use Case: DeleteWatchlistItemUseCase
"""

import uuid

from app.domain.exceptions.domain_exceptions import (
    UnauthorizedHoldingAccessError,
    WatchlistItemNotFoundError,
)
from app.domain.repositories.watchlist_repository import WatchlistRepository


class DeleteWatchlistItemUseCase:
    """Use case untuk menghapus item watchlist, dengan validasi kepemilikan."""

    def __init__(self, watchlist_repository: WatchlistRepository) -> None:
        self._watchlist_repository = watchlist_repository

    async def execute(self, item_id: uuid.UUID, user_id: uuid.UUID) -> None:
        item = await self._watchlist_repository.find_by_id(item_id)
        if item is None:
            raise WatchlistItemNotFoundError(f"Watchlist item tidak ditemukan: {item_id}")

        if item.user_id != user_id:
            raise UnauthorizedHoldingAccessError(
                "Anda tidak memiliki akses untuk menghapus item ini"
            )

        await self._watchlist_repository.delete(item_id)
