"""
Dependency Injection: ML Walk-Forward Backtesting Use Case
"""

from fastapi import Depends

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_ml_walk_forward_backtest import (
    RunMLWalkForwardBacktestUseCase,
)
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_historical_market_data_use_case,
)


async def get_run_ml_walk_forward_backtest_use_case(
    historical_market_data_use_case: GetHistoricalMarketDataUseCase = Depends(
        get_historical_market_data_use_case
    ),
) -> RunMLWalkForwardBacktestUseCase:
    return RunMLWalkForwardBacktestUseCase(historical_market_data_use_case)
