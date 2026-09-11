"""
Infrastructure Implementation: PostgreSQLHistoricalPriceRepository

Implementasi konkret dari HistoricalPriceRepository menggunakan
SQLAlchemy async + PostgreSQL. Upsert lewat `INSERT ... ON CONFLICT
(symbol, date, interval) DO UPDATE` -- SATU statement atomik, aman
dipanggil berulang dengan bar yang tumpang tindih (idempotent),
mengikuti pola yang sama dengan PostgreSQLHoldingRepository.add_or_average_in
(P1-2).
"""

import uuid
from datetime import date as date_type
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.repositories.historical_price_repository import HistoricalPriceRepository
from app.infrastructure.database.models import HistoricalPriceBarModel


class PostgreSQLHistoricalPriceRepository(HistoricalPriceRepository):
    """Implementasi HistoricalPriceRepository menggunakan PostgreSQL via SQLAlchemy async."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_bars(self, bars: list[HistoricalPriceBar]) -> None:
        if not bars:
            return

        now = datetime.now(timezone.utc)
        for bar in bars:
            insert_stmt = pg_insert(HistoricalPriceBarModel).values(
                id=uuid.uuid4(),
                symbol=bar.symbol,
                date=bar.date,
                interval=bar.interval.value,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                adjusted_close=bar.adjusted_close,
                volume=bar.volume,
                created_at=now,
                updated_at=now,
            )
            upsert_stmt = insert_stmt.on_conflict_do_update(
                constraint="uq_historical_price_bar",
                set_={
                    "open": insert_stmt.excluded.open,
                    "high": insert_stmt.excluded.high,
                    "low": insert_stmt.excluded.low,
                    "close": insert_stmt.excluded.close,
                    "adjusted_close": insert_stmt.excluded.adjusted_close,
                    "volume": insert_stmt.excluded.volume,
                    "updated_at": insert_stmt.excluded.updated_at,
                },
            )
            await self._session.execute(upsert_stmt)

        await self._session.commit()

    async def find_by_symbol_and_range(
        self,
        symbol: str,
        start_date: date_type,
        end_date: date_type,
        interval: PriceInterval,
    ) -> list[HistoricalPriceBar]:
        stmt = (
            select(HistoricalPriceBarModel)
            .where(
                HistoricalPriceBarModel.symbol == symbol,
                HistoricalPriceBarModel.date >= start_date,
                HistoricalPriceBarModel.date <= end_date,
                HistoricalPriceBarModel.interval == interval.value,
            )
            .order_by(HistoricalPriceBarModel.date.asc())
        )
        result = await self._session.execute(stmt)
        models = result.scalars().all()
        return [self._to_domain(model) for model in models]

    @staticmethod
    def _to_domain(model: HistoricalPriceBarModel) -> HistoricalPriceBar:
        return HistoricalPriceBar(
            symbol=model.symbol,
            date=model.date,
            interval=PriceInterval(model.interval),
            open=model.open,
            high=model.high,
            low=model.low,
            close=model.close,
            adjusted_close=model.adjusted_close,
            volume=model.volume,
        )
