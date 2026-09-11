"""
Dependency Injection: Portfolio Report Use Case
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.generate_portfolio_report import GeneratePortfolioReportUseCase
from app.domain.repositories.market_data_repository import MarketDataRepository
from app.infrastructure.database.session import get_db_session
from app.infrastructure.repositories.postgres_holding_repository import PostgreSQLHoldingRepository
from app.presentation.dependencies.market_data_dependencies import get_market_data_repository


async def get_generate_portfolio_report_use_case(
    session: AsyncSession = Depends(get_db_session),
    market_data_repository: MarketDataRepository = Depends(get_market_data_repository),
) -> GeneratePortfolioReportUseCase:
    return GeneratePortfolioReportUseCase(
        PostgreSQLHoldingRepository(session), market_data_repository
    )
