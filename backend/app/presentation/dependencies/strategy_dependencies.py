"""
Dependency Injection: Strategy Builder Use Cases
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.backtest_strategy import BacktestStrategyUseCase
from app.application.use_cases.backtest_strategy_from_historical_data import (
    BacktestStrategyFromHistoricalDataUseCase,
)
from app.application.use_cases.create_strategy import CreateStrategyUseCase
from app.application.use_cases.delete_strategy import DeleteStrategyUseCase
from app.application.use_cases.generate_ml_signal import GenerateMLSignalUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_strategy import GetStrategyUseCase, ListStrategiesUseCase
from app.application.use_cases.update_strategy import UpdateStrategyUseCase
from app.infrastructure.database.session import get_db_session
from app.infrastructure.repositories.postgres_strategy_repository import (
    PostgreSQLStrategyRepository,
)
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_historical_market_data_use_case,
)
from app.presentation.dependencies.ml_dependencies import get_generate_ml_signal_use_case


async def get_create_strategy_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> CreateStrategyUseCase:
    return CreateStrategyUseCase(PostgreSQLStrategyRepository(session))


async def get_update_strategy_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> UpdateStrategyUseCase:
    return UpdateStrategyUseCase(PostgreSQLStrategyRepository(session))


async def get_delete_strategy_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> DeleteStrategyUseCase:
    return DeleteStrategyUseCase(PostgreSQLStrategyRepository(session))


async def get_get_strategy_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> GetStrategyUseCase:
    return GetStrategyUseCase(PostgreSQLStrategyRepository(session))


async def get_list_strategies_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> ListStrategiesUseCase:
    return ListStrategiesUseCase(PostgreSQLStrategyRepository(session))


async def get_backtest_strategy_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> BacktestStrategyUseCase:
    return BacktestStrategyUseCase(PostgreSQLStrategyRepository(session))


async def get_backtest_strategy_from_historical_data_use_case(
    session: AsyncSession = Depends(get_db_session),
    historical_market_data_use_case: GetHistoricalMarketDataUseCase = Depends(
        get_historical_market_data_use_case
    ),
    generate_ml_signal_use_case: GenerateMLSignalUseCase = Depends(
        get_generate_ml_signal_use_case
    ),
) -> BacktestStrategyFromHistoricalDataUseCase:
    return BacktestStrategyFromHistoricalDataUseCase(
        PostgreSQLStrategyRepository(session),
        historical_market_data_use_case,
        generate_ml_signal_use_case,
    )
