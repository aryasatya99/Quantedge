"""Dependency Injection: Event-Driven Backtest Use Case"""

from fastapi import Depends

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_event_driven_backtest import RunEventDrivenBacktestUseCase
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_historical_market_data_use_case,
)


async def get_run_event_driven_backtest_use_case(
    historical_market_data_use_case: GetHistoricalMarketDataUseCase = Depends(
        get_historical_market_data_use_case
    ),
) -> RunEventDrivenBacktestUseCase:
    return RunEventDrivenBacktestUseCase(historical_market_data_use_case)
