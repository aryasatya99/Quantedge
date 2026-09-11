"""
Database Session Management

Modul ini bertanggung jawab membuat SQLAlchemy async engine dan
menyediakan session per-request lewat dependency injection FastAPI.

Kenapa engine dibuat sekali di level modul (bukan per-request)?
Karena engine merepresentasikan CONNECTION POOL, bukan koneksi tunggal.
Membuat ulang engine setiap request akan sangat boros resource.
Session-lah yang dibuat baru setiap request, bukan engine-nya.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=(settings.APP_ENV == "development"),
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency FastAPI untuk menyediakan session database per-request.

    Pola 'yield' di sini memastikan session SELALU ditutup (lewat blok
    finally implisit dari context manager 'async with'), bahkan jika
    terjadi exception di tengah request — mencegah connection leak.
    """
    async with AsyncSessionLocal() as session:
        yield session
