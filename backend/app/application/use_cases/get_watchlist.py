"""
Use Case: GetWatchlistUseCase
"""

import uuid

from app.application.dto.watchlist_dto import WatchlistItemOutput
from app.domain.repositories.watchlist_repository import WatchlistRepository


class GetWatchlistUseCase:
    """Use case untuk mengambil seluruh watchlist milik user."""

    def __init__(self, watchlist_repository: WatchlistRepository) -> None:
        self._watchlist_repository = watchlist_repository

    async def execute(self, user_id: uuid.UUID) -> list[WatchlistItemOutput]:
        items = await self._watchlist_repository.find_all_by_user(user_id)
        return [
            WatchlistItemOutput(id=i.id, symbol=str(i.symbol), added_at=i.added_at)
            for i in items
        ]
