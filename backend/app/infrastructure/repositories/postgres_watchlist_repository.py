"""
Infrastructure Implementation: PostgreSQLWatchlistRepository
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.watchlist_item import WatchlistItem
from app.domain.repositories.watchlist_repository import WatchlistRepository
from app.domain.value_objects.stock_symbol import StockSymbol
from app.infrastructure.database.models import WatchlistItemModel


class PostgreSQLWatchlistRepository(WatchlistRepository):
    """Implementasi WatchlistRepository menggunakan PostgreSQL via SQLAlchemy async."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, item: WatchlistItem) -> WatchlistItem:
        model = self._to_model(item)
        merged_model = await self._session.merge(model)
        await self._session.commit()
        await self._session.refresh(merged_model)
        return self._to_domain(merged_model)

    async def find_all_by_user(self, user_id: uuid.UUID) -> list[WatchlistItem]:
        stmt = select(WatchlistItemModel).where(WatchlistItemModel.user_id == user_id)
        result = await self._session.execute(stmt)
        models = result.scalars().all()
        return [self._to_domain(model) for model in models]

    async def exists_by_user_and_symbol(self, user_id: uuid.UUID, symbol: str) -> bool:
        stmt = select(WatchlistItemModel.id).where(
            WatchlistItemModel.user_id == user_id,
            WatchlistItemModel.symbol == symbol,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def find_by_id(self, item_id: uuid.UUID) -> WatchlistItem | None:
        stmt = select(WatchlistItemModel).where(WatchlistItemModel.id == item_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def delete(self, item_id: uuid.UUID) -> None:
        model = await self._session.get(WatchlistItemModel, item_id)
        if model is not None:
            await self._session.delete(model)
            await self._session.commit()

    @staticmethod
    def _to_domain(model: WatchlistItemModel) -> WatchlistItem:
        return WatchlistItem(
            id=model.id,
            user_id=model.user_id,
            symbol=StockSymbol(model.symbol),
            added_at=model.added_at,
        )

    @staticmethod
    def _to_model(item: WatchlistItem) -> WatchlistItemModel:
        return WatchlistItemModel(
            id=item.id,
            user_id=item.user_id,
            symbol=str(item.symbol),
            added_at=item.added_at,
        )
