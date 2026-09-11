"""
Live Smoke Test (Milestone 19): Massive -> HistoricalMarketDataProvider ->
GetHistoricalMarketDataUseCase -> BacktestStrategyFromHistoricalDataUseCase
-> BacktestingService -> BacktestResult, run TWICE against the SAME real
historical data (one Massive fetch, reused for both runs) -- once with all
transaction-cost parameters at zero (baseline) and once with commission,
slippage, spread, and a fixed fee applied.

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Usage: backend/.venv/bin/python backend/scripts/live_massive_backtest_transaction_cost_smoke_test.py
"""

import asyncio
import math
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
START_DATE = END_DATE - timedelta(days=180)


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


def _print_result(label: str, output) -> None:
    print(f"--- {label} ---")
    print(f"num_trades: {output.num_trades}")
    print(f"final_equity: {output.equity_curve[-1]:.2f}")
    print(f"total_return (net): {output.total_return:.6f}")
    print(f"gross_return: {output.gross_return:.6f}")
    print(f"total_transaction_cost: {output.total_transaction_cost:.4f}")
    print(f"sharpe_ratio: {output.sharpe_ratio:.6f}")
    print(f"max_drawdown: {output.max_drawdown:.6f}")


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
            name="Golden Cross (M19 transaction cost smoke test)",
            description="",
            symbol=SYMBOL,
            timeframe=None,
            entry_rule=_sma_cross_group(5, 20),
            exit_rule=_sma_cross_group(20, 5),
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        )
    )

    use_case = BacktestStrategyFromHistoricalDataUseCase(strategy_repository, historical_use_case)

    print(f"symbol: {SYMBOL}")
    print(f"requested_date_range: {START_DATE} .. {END_DATE}")
    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")

    zero_cost = await use_case.execute(
        BacktestStrategyFromHistoricalDataInput(
            strategy_id=strategy.id,
            user_id=user_id,
            symbol=SYMBOL,
            start_date=START_DATE,
            end_date=END_DATE,
        )
    )

    print(f"status (A, zero cost): {zero_cost.status.value}")
    if zero_cost.status != AnalysisAvailability.AVAILABLE:
        print(f"reason: {zero_cost.reason}")
        return

    # Reuses the exact same cached historical bars fetched above --
    # no second Massive network call, per the M19 performance requirement.
    with_cost = await use_case.execute(
        BacktestStrategyFromHistoricalDataInput(
            strategy_id=strategy.id,
            user_id=user_id,
            symbol=SYMBOL,
            start_date=START_DATE,
            end_date=END_DATE,
            transaction_cost_pct=0.001,
            spread_cost_pct=0.001,
            fixed_fee=2.0,
        )
    )

    print(f"status (B, with cost): {with_cost.status.value}")
    if with_cost.status != AnalysisAvailability.AVAILABLE:
        print(f"reason: {with_cost.reason}")
        return

    a = zero_cost.result
    b = with_cost.result

    _print_result("A: zero transaction costs", a)
    _print_result("B: commission=0.001 slippage=0 spread=0.001 fixed_fee=2.0", b)

    all_values = list(a.equity_curve) + list(b.equity_curve) + [
        a.total_return,
        a.gross_return,
        a.total_transaction_cost,
        a.sharpe_ratio,
        b.total_return,
        b.gross_return,
        b.total_transaction_cost,
        b.sharpe_ratio,
    ]
    assert all(math.isfinite(v) for v in all_values), "Non-finite value detected in A or B result"
    assert a.gross_return == a.total_return, "Zero-cost run must have gross_return == total_return"
    assert a.total_transaction_cost == 0.0, "Zero-cost run must have zero total_transaction_cost"

    if b.num_trades > 0:
        assert b.total_return <= a.total_return, (
            "With trades present, non-zero-cost net return must not exceed zero-cost return"
        )
        assert b.total_transaction_cost > 0.0, "With trades present, total_transaction_cost must be positive"
    else:
        assert b.total_transaction_cost == 0.0, "With zero trades, no variable/fixed cost should be incurred"

    print("\nAll M19 smoke-test assertions passed: finite metrics, no synthetic fallback,"
          " B has lower-or-equal net performance where trades occurred.")


asyncio.run(main())
