"""
Integration Tests: AddHoldingUseCase concurrency (P1-2)

Regression test untuk race condition lost-update di AddHoldingUseCase:
dua (atau lebih) request "tambah holding" konkuren untuk (user_id, symbol)
yang sama dulunya bisa diam-diam kehilangan salah satu update, karena
implementasi lama melakukan SELECT -> hitung di Python -> UPDATE lewat
DUA operasi DB terpisah, tanpa row lock di antaranya.

WAJIB pakai PostgreSQL sungguhan -- FakeHoldingRepository in-memory
TIDAK bisa mereproduksi race ini (tidak ada I/O nyata yang bisa
diinterleave antara baca dan tulis di dalam satu proses Python biasa).
Test ini otomatis di-skip kalau PostgreSQL tidak reachable (mis. Docker
belum dijalankan), supaya tidak mem-block `pytest -q` di lingkungan yang
tidak menyalakan Docker.

Setiap "request konkuren" disimulasikan dengan sesi SQLAlchemy TERPISAH
(persis seperti FastAPI memberi satu AsyncSession baru per HTTP request),
dijalankan lewat asyncio.gather -- bukan pemanggilan sequential.
"""

import asyncio
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.application.dto.portfolio_dto import AddHoldingInput
from app.application.use_cases.add_holding import AddHoldingUseCase
from app.core.config import get_settings
from app.domain.entities.user import User
from app.domain.exceptions.domain_exceptions import InvalidQuantityError
from app.domain.value_objects.email import Email
from app.infrastructure.database.models import HoldingModel, UserModel
from app.infrastructure.repositories.postgres_holding_repository import PostgreSQLHoldingRepository
from app.infrastructure.repositories.postgres_user_repository import PostgreSQLUserRepository

settings = get_settings()


async def _postgres_reachable() -> bool:
    engine = create_async_engine(settings.DATABASE_URL)
    try:
        async with engine.connect():
            return True
    except OperationalError:
        return False
    finally:
        await engine.dispose()


@pytest.fixture
async def db_available():
    if not await _postgres_reachable():
        pytest.skip(
            "PostgreSQL tidak reachable di DATABASE_URL saat ini -- "
            "test integrasi concurrency P1-2 dilewati. Jalankan "
            "`docker compose up -d postgres` untuk mengaktifkan test ini."
        )


@pytest.fixture
async def session_factory(db_available):
    """
    Engine BARU per test function (bukan module-scoped): setiap async test
    di pytest-asyncio (mode=auto, tanpa loop scope eksplisit) mendapat
    event loop-nya sendiri, dan koneksi asyncpg terikat ke event loop
    tempat ia dibuat -- reuse engine/pool lintas test function meledak
    dengan "another operation is in progress" karena koneksi lama masih
    terikat ke event loop test sebelumnya yang sudah ditutup.
    """
    engine = create_async_engine(settings.DATABASE_URL)
    yield async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    await engine.dispose()


@pytest.fixture
async def test_user_id(session_factory):
    """User sungguhan di DB (holdings.user_id FK ke users.id)."""
    async with session_factory() as session:
        user_repo = PostgreSQLUserRepository(session)
        user = User.create_new(
            email=Email(f"p1-2-concurrency-{uuid.uuid4()}@example.com"),
            hashed_password="not-a-real-hash",
            full_name="P1-2 Concurrency Test User",
        )
        saved = await user_repo.save(user)
        user_id = saved.id

    yield user_id

    # ondelete="CASCADE" (P1 migration) otomatis membersihkan holdings terkait.
    async with session_factory() as session:
        await session.execute(delete(UserModel).where(UserModel.id == user_id))
        await session.commit()


async def _add_holding(session_factory, user_id, symbol, quantity, price):
    """Simulasikan satu HTTP request: sesi DB baru, use case baru, satu execute()."""
    async with session_factory() as session:
        repository = PostgreSQLHoldingRepository(session)
        use_case = AddHoldingUseCase(repository)
        return await use_case.execute(
            AddHoldingInput(
                user_id=user_id, symbol=symbol, quantity=quantity, average_buy_price=price
            )
        )


async def _current_quantity(session_factory, user_id, symbol) -> Decimal:
    async with session_factory() as session:
        repository = PostgreSQLHoldingRepository(session)
        holding = await repository.find_by_user_and_symbol(user_id, symbol)
        return holding.quantity


class TestAddHoldingConcurrencyRealDatabase:
    async def test_two_concurrent_adds_do_not_lose_update(self, session_factory, test_user_id):
        """
        Skenario persis dari deskripsi bug: quantity awal 10, dua request
        konkuren +5 dan +3. Hasil HARUS 18 (10+5+3) -- bukan 15 atau 13
        (yang berarti salah satu update hilang/tertimpa).
        """
        symbol = "BINANCE:BTCUSDT"
        await _add_holding(session_factory, test_user_id, symbol, Decimal("10"), Decimal("100"))

        await asyncio.gather(
            _add_holding(session_factory, test_user_id, symbol, Decimal("5"), Decimal("100")),
            _add_holding(session_factory, test_user_id, symbol, Decimal("3"), Decimal("100")),
        )

        final_quantity = await _current_quantity(session_factory, test_user_id, symbol)
        assert final_quantity == Decimal("18")

    async def test_ten_concurrent_adds_of_one_do_not_lose_update(self, session_factory, test_user_id):
        """10 request konkuren, masing-masing +1, dari quantity awal 0 -- hasil harus 10."""
        symbol = "AAPL"

        await asyncio.gather(
            *[
                _add_holding(session_factory, test_user_id, symbol, Decimal("1"), Decimal("100"))
                for _ in range(10)
            ]
        )

        final_quantity = await _current_quantity(session_factory, test_user_id, symbol)
        assert final_quantity == Decimal("10")

    async def test_failed_concurrent_add_does_not_corrupt_successful_ones(
        self, session_factory, test_user_id
    ):
        """
        Satu request valid (+5) berjalan BERSAMAAN dengan satu request
        invalid (quantity negatif, ditolak validasi sebelum menyentuh DB).
        Request yang gagal tidak boleh mengorupsi/menghilangkan hasil dari
        request yang berhasil di sisinya.
        """
        symbol = "MSFT"
        await _add_holding(session_factory, test_user_id, symbol, Decimal("10"), Decimal("100"))

        results = await asyncio.gather(
            _add_holding(session_factory, test_user_id, symbol, Decimal("5"), Decimal("100")),
            _add_holding(session_factory, test_user_id, symbol, Decimal("-1"), Decimal("100")),
            return_exceptions=True,
        )

        assert isinstance(results[1], InvalidQuantityError)
        assert not isinstance(results[0], Exception)

        final_quantity = await _current_quantity(session_factory, test_user_id, symbol)
        assert final_quantity == Decimal("15")

    async def test_concurrent_first_time_buys_of_same_symbol_do_not_duplicate_row(
        self, session_factory, test_user_id
    ):
        """
        Bonus case yang ikut diperbaiki oleh solusi atomik yang sama: dua
        request "beli symbol BARU" (belum pernah dimiliki) untuk symbol
        yang sama, konkuren -- sebelumnya berpotensi race di INSERT
        (dua-duanya melihat "belum ada" lalu dua-duanya INSERT). Hasil
        akhir harus SATU baris dengan quantity gabungan, bukan dua baris
        atau IntegrityError yang bocor ke API.
        """
        symbol = "GOOGL"

        await asyncio.gather(
            _add_holding(session_factory, test_user_id, symbol, Decimal("2"), Decimal("100")),
            _add_holding(session_factory, test_user_id, symbol, Decimal("3"), Decimal("100")),
        )

        async with session_factory() as session:
            stmt = select(HoldingModel).where(
                HoldingModel.user_id == test_user_id, HoldingModel.symbol == symbol
            )
            result = await session.execute(stmt)
            rows = result.scalars().all()

        assert len(rows) == 1
        assert rows[0].quantity == Decimal("5")
