"""
Dependency Injection: Generic Factor Model Use Cases
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.analyze_factor_model import AnalyzeFactorModelUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.list_available_factors import ListAvailableFactorsUseCase
from app.domain.repositories.market_data_repository import MarketDataRepository
from app.infrastructure.database.session import get_db_session
from app.infrastructure.repositories.postgres_holding_repository import PostgreSQLHoldingRepository
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_return_series_use_case,
)
from app.presentation.dependencies.market_data_dependencies import get_market_data_repository


def get_list_available_factors_use_case() -> ListAvailableFactorsUseCase:
    return ListAvailableFactorsUseCase()


async def get_analyze_factor_model_use_case(
    session: AsyncSession = Depends(get_db_session),
    market_data_repository: MarketDataRepository = Depends(get_market_data_repository),
    return_series_use_case: GetReturnSeriesUseCase = Depends(get_return_series_use_case),
) -> AnalyzeFactorModelUseCase:
    return AnalyzeFactorModelUseCase(
        PostgreSQLHoldingRepository(session), market_data_repository, return_series_use_case
    )
