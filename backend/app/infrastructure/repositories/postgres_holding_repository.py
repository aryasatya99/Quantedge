"""
Infrastructure Implementation: PostgreSQLHoldingRepository

Implementasi konkret dari HoldingRepository menggunakan SQLAlchemy
async + PostgreSQL. Mengikuti pola yang sama persis dengan
PostgreSQLUserRepository (Milestone 2): method privat _to_domain dan
_to_model untuk menerjemahkan antara domain entity dan ORM model.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.holding import Holding
from app.domain.repositories.holding_repository import HoldingRepository
from app.domain.value_objects.stock_symbol import StockSymbol
from app.infrastructure.database.models import HoldingModel


class PostgreSQLHoldingRepository(HoldingRepository):
    """Implementasi HoldingRepository menggunakan PostgreSQL via SQLAlchemy async."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, holding: Holding) -> Holding:
        """Menyimpan holding baru atau memperbarui holding yang sudah ada."""
        model = self._to_model(holding)
        merged_model = await self._session.merge(model)
        await self._session.commit()
        await self._session.refresh(merged_model)
        return self._to_domain(merged_model)

    async def add_or_average_in(self, holding: Holding) -> Holding:
        """
        Insert-atau-average-in ATOMIK lewat satu statement
        `INSERT ... ON CONFLICT (user_id, symbol) DO UPDATE`.

        Kenapa bukan SELECT-lalu-UPDATE (seperti save())? Karena SELECT
        biasa tidak mengunci baris -- dua request konkuren bisa sama-sama
        membaca quantity lama sebelum salah satu commit, lalu yang commit
        belakangan MENIMPA hasil yang duluan (lost update). Dengan
        ON CONFLICT DO UPDATE, seluruh baca-hitung-tulis terjadi dalam SATU
        statement yang dieksekusi Postgres sendiri secara atomik -- Postgres
        otomatis mengunci baris target selama statement berjalan, sehingga
        request kedua yang konkuren akan menunggu (bukan membaca data basi),
        lalu menghitung ulang dari nilai yang SUDAH ter-commit oleh request
        pertama. Ini juga aman dipakai lintas banyak instance/replica
        backend sekaligus, karena jaminannya murni di level database, bukan
        lock di level proses Python.
        """
        insert_stmt = pg_insert(HoldingModel).values(
            id=holding.id,
            user_id=holding.user_id,
            symbol=str(holding.symbol),
            quantity=holding.quantity,
            average_buy_price=holding.average_buy_price,
            created_at=holding.created_at,
            updated_at=holding.updated_at,
        )
        new_quantity = HoldingModel.quantity + insert_stmt.excluded.quantity
        upsert_stmt = (
            insert_stmt.on_conflict_do_update(
                constraint="uq_holdings_user_symbol",
                set_={
                    "quantity": new_quantity,
                    "average_buy_price": (
                        HoldingModel.quantity * HoldingModel.average_buy_price
                        + insert_stmt.excluded.quantity * insert_stmt.excluded.average_buy_price
                    )
                    / new_quantity,
                    "updated_at": insert_stmt.excluded.updated_at,
                },
            )
            .returning(HoldingModel)
        )

        result = await self._session.execute(upsert_stmt)
        await self._session.commit()
        model = result.scalar_one()
        return self._to_domain(model)

    async def find_by_id(self, holding_id: uuid.UUID) -> Holding | None:
        """Mencari holding berdasarkan ID."""
        stmt = select(HoldingModel).where(HoldingModel.id == holding_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def find_all_by_user(self, user_id: uuid.UUID) -> list[Holding]:
        """Mengambil semua holding milik satu user."""
        stmt = select(HoldingModel).where(HoldingModel.user_id == user_id)
        result = await self._session.execute(stmt)
        models = result.scalars().all()
        return [self._to_domain(model) for model in models]

    async def find_by_user_and_symbol(
        self, user_id: uuid.UUID, symbol: str
    ) -> Holding | None:
        """Mencari holding milik user untuk symbol tertentu."""
        stmt = select(HoldingModel).where(
            HoldingModel.user_id == user_id,
            HoldingModel.symbol == symbol,
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model else None

    async def delete(self, holding_id: uuid.UUID) -> None:
        """Menghapus holding berdasarkan ID."""
        model = await self._session.get(HoldingModel, holding_id)
        if model is not None:
            await self._session.delete(model)
            await self._session.commit()

    @staticmethod
    def _to_domain(model: HoldingModel) -> Holding:
        """Mengonversi ORM model (HoldingModel) menjadi domain entity (Holding)."""
        return Holding(
            id=model.id,
            user_id=model.user_id,
            symbol=StockSymbol(model.symbol),
            quantity=model.quantity,
            average_buy_price=model.average_buy_price,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    @staticmethod
    def _to_model(holding: Holding) -> HoldingModel:
        """Mengonversi domain entity (Holding) menjadi ORM model (HoldingModel)."""
        return HoldingModel(
            id=holding.id,
            user_id=holding.user_id,
            symbol=str(holding.symbol),
            quantity=holding.quantity,
            average_buy_price=holding.average_buy_price,
            created_at=holding.created_at,
            updated_at=holding.updated_at,
        )
