"""
Dependency Injection: Portfolio Use Cases
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.add_holding import AddHoldingUseCase
from app.application.use_cases.delete_holding import DeleteHoldingUseCase
from app.application.use_cases.get_portfolio import GetPortfolioUseCase
from app.application.use_cases.update_holding import UpdateHoldingUseCase
from app.infrastructure.database.session import get_db_session
from app.infrastructure.repositories.postgres_holding_repository import PostgreSQLHoldingRepository


async def get_add_holding_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> AddHoldingUseCase:
    return AddHoldingUseCase(PostgreSQLHoldingRepository(session))


async def get_portfolio_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> GetPortfolioUseCase:
    return GetPortfolioUseCase(PostgreSQLHoldingRepository(session))


async def get_update_holding_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> UpdateHoldingUseCase:
    return UpdateHoldingUseCase(PostgreSQLHoldingRepository(session))


async def get_delete_holding_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> DeleteHoldingUseCase:
    return DeleteHoldingUseCase(PostgreSQLHoldingRepository(session))
