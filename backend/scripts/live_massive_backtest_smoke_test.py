"""
Live Smoke Test: Massive -> HistoricalMarketDataProvider ->
GetHistoricalMarketDataUseCase -> BacktestStrategyFromHistoricalDataUseCase
-> BacktestingService -> BacktestResult

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Usage: backend/.venv/bin/python backend/scripts/live_massive_backtest_smoke_test.py
"""

import asyncio
import uuid
from datetime import date, timedelta

from app.application.dto.strategy_dto import BacktestStrategyFromHistoricalDataInput, SaveStrategyInput
from app.application.use_cases.backtest_strategy_from_historical_data import (
    BacktestStrategyFromHistoricalDataUseCase,
)
from app.application.use_cases.create_strategy import CreateStrategyUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.core.config import get_settings
from app.domain.entities.strategy_definition import (
    ComparisonOperator,
    Condition,
    ConditionGroup,
    IndicatorType,
    LogicalOperator,
    Operand,
    OperandType,
    PositionSizing,
    PositionSizingType,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_strategy_repository import FakeStrategyRepository

SYMBOL = "AAPL"
END_DATE = date(2026, 8, 7)
START_DATE = END_DATE - timedelta(days=180)  # ~4-5 months of calendar days -> comfortably >=60 trading bars


def _sma_cross_group(short: int, long: int) -> ConditionGroup:
    return ConditionGroup(
        operator=LogicalOperator.AND,
        conditions=[
            Condition(
                left=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=short),
                operator=ComparisonOperator.GREATER_THAN,
                right=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=long),
            )
        ],
    )


async def main() -> None:
    settings = get_settings()
    assert settings.MASSIVE_API_KEY, "MASSIVE_API_KEY tidak dikonfigurasi di backend/.env"

    provider = MassiveHistoricalMarketDataProvider(settings.MASSIVE_API_KEY, settings.MASSIVE_BASE_URL)
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)

    strategy_repository = FakeStrategyRepository()
    user_id = uuid.uuid4()
    strategy = await CreateStrategyUseCase(strategy_repository).execute(
        SaveStrategyInput(
            user_id=user_id,
            name="Golden Cross (live smoke test)",
            description="",
            symbol=SYMBOL,
            timeframe=None,
            entry_rule=_sma_cross_group(5, 20),
            exit_rule=_sma_cross_group(20, 5),
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        )
    )

    use_case = BacktestStrategyFromHistoricalDataUseCase(strategy_repository, historical_use_case)

    result = await use_case.execute(
        BacktestStrategyFromHistoricalDataInput(
            strategy_id=strategy.id,
            user_id=user_id,
            symbol=SYMBOL,
            start_date=START_DATE,
            end_date=END_DATE,
        )
    )

    print(f"symbol: {SYMBOL}")
    print(f"requested_date_range: {START_DATE} .. {END_DATE}")
    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")
    print(f"status: {result.status.value}")
    print(f"observations_used: {result.observations_used}")

    if result.status != AnalysisAvailability.AVAILABLE:
        print(f"reason: {result.reason}")
        return

    bars = historical_repository._storage  # noqa: SLF001 -- smoke-test-only introspection
    bar_dates = sorted(d for (_sym, d, _interval) in bars.keys())
    print(f"num_historical_bars: {len(bar_dates)}")
    print(f"first_date: {bar_dates[0]}")
    print(f"last_date: {bar_dates[-1]}")

    output = result.result
    print(f"num_trades: {output.num_trades}")
    print(f"final_equity: {output.equity_curve[-1]:.2f}")
    print(f"total_return: {output.total_return:.6f}")
    print(f"max_drawdown: {output.max_drawdown:.6f}")
    print(f"max_drawdown_duration: {output.max_drawdown_duration} periods")
    print(f"recovery_duration: {output.recovery_duration}")
    print(f"recovery_factor: {output.recovery_factor:.6f}")
    print(f"sharpe_ratio: {output.sharpe_ratio:.6f}")


asyncio.run(main())
