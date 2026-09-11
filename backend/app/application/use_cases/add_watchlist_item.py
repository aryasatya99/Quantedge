"""
Use Case: AddWatchlistItemUseCase
"""

from app.application.dto.watchlist_dto import AddWatchlistItemInput, WatchlistItemOutput
from app.domain.entities.watchlist_item import WatchlistItem
from app.domain.exceptions.domain_exceptions import WatchlistItemAlreadyExistsError
from app.domain.repositories.watchlist_repository import WatchlistRepository
from app.domain.value_objects.stock_symbol import StockSymbol


class AddWatchlistItemUseCase:
    """Use case untuk menambah symbol ke watchlist user."""

    def __init__(self, watchlist_repository: WatchlistRepository) -> None:
        self._watchlist_repository = watchlist_repository

    async def execute(self, input_data: AddWatchlistItemInput) -> WatchlistItemOutput:
        symbol = StockSymbol(input_data.symbol)

        already_exists = await self._watchlist_repository.exists_by_user_and_symbol(
            input_data.user_id, str(symbol)
        )
        if already_exists:
            raise WatchlistItemAlreadyExistsError(
                f"Symbol {symbol} sudah ada di watchlist Anda"
            )

        item = WatchlistItem.create_new(user_id=input_data.user_id, symbol=symbol)
        saved = await self._watchlist_repository.save(item)

        return WatchlistItemOutput(id=saved.id, symbol=str(saved.symbol), added_at=saved.added_at)
