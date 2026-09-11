"""
Dependency Injection: Watchlist Use Cases

Mengikuti pola yang sama persis dengan portfolio_dependencies.py --
sebelumnya watchlist_router.py membangun PostgreSQLWatchlistRepository
langsung inline dari Depends(get_db_session), yang membuat router ini
tidak bisa diuji di level HTTP dengan fake repository (tidak konsisten
dengan pola use-case-factory yang sudah dipakai auth_dependencies.py
dan portfolio_dependencies.py). [P1-4]
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.add_watchlist_item import AddWatchlistItemUseCase
from app.application.use_cases.delete_watchlist_item import DeleteWatchlistItemUseCase
from app.application.use_cases.get_watchlist import GetWatchlistUseCase
from app.infrastructure.database.session import get_db_session
from app.infrastructure.repositories.postgres_watchlist_repository import (
    PostgreSQLWatchlistRepository,
)


async def get_add_watchlist_item_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> AddWatchlistItemUseCase:
    return AddWatchlistItemUseCase(PostgreSQLWatchlistRepository(session))


async def get_watchlist_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> GetWatchlistUseCase:
    return GetWatchlistUseCase(PostgreSQLWatchlistRepository(session))


async def get_delete_watchlist_item_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> DeleteWatchlistItemUseCase:
    return DeleteWatchlistItemUseCase(PostgreSQLWatchlistRepository(session))
