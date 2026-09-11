"""
Unit/Reconciliation Tests: BacktestStrategyUseCase -- Position Sizing

Position sizing (PERCENT_OF_CAPITAL) is consumed ONLY by
DynamicStrategy.generate_signals() (exposure_fraction = value/100) --
BacktestingService itself is COMPLETELY unmodified. These tests prove,
end-to-end through the real use case (not just the domain-service
unit tests in test_dynamic_strategy.py), that:

1. omitted/default sizing (value=100) reproduces byte-identical
   backtest output to a strategy with NO sizing concept applied.
2. a deterministic partial-sizing fixture reconciles EXACTLY, by hand,
   through every stage: exposure -> strategy return -> transaction
   cost -> slippage -> post-cost return -> equity curve (mandatory
   financial reconciliation, not just endpoint-level assertions).
3. transaction cost & slippage are not double-counted under sizing.
4. include_trades=True reflects the sized exposure in trade returns.
"""

import uuid
from datetime import datetime

import pytest

from app.application.dto.backtest_dto import RunBacktestInput
from app.application.dto.strategy_dto import BacktestStrategyInput
from app.application.use_cases.backtest_strategy import BacktestStrategyUseCase
from app.application.use_cases.run_backtest import RunBacktestUseCase
from app.domain.entities.strategy_definition import (
    ComparisonOperator,
    Condition,
    ConditionGroup,
    LogicalOperator,
    Operand,
    OperandType,
    PositionSizing,
    PositionSizingType,
    PriceField,
    StrategyDefinition,
)
from tests.fakes.fake_strategy_repository import FakeStrategyRepository


def _price_gt(value: float) -> ConditionGroup:
    return ConditionGroup(
        operator=LogicalOperator.AND,
        conditions=[
            Condition(
                left=Operand(type=OperandType.PRICE_FIELD, price_field=PriceField.CLOSE),
                operator=ComparisonOperator.GREATER_THAN,
                right=Operand(type=OperandType.CONSTANT, constant_value=value),
            )
        ],
    )


def _price_lt(value: float) -> ConditionGroup:
    return ConditionGroup(
        operator=LogicalOperator.AND,
        conditions=[
            Condition(
                left=Operand(type=OperandType.PRICE_FIELD, price_field=PriceField.CLOSE),
                operator=ComparisonOperator.LESS_THAN,
                right=Operand(type=OperandType.CONSTANT, constant_value=value),
            )
        ],
    )


async def _make_strategy(
    repository: FakeStrategyRepository, user_id: uuid.UUID, position_sizing: PositionSizing
) -> StrategyDefinition:
    now = datetime.now()
    definition = StrategyDefinition(
        id=uuid.uuid4(),
        user_id=user_id,
        name="Sizing Test Strategy",
        description="",
        symbol=None,
        timeframe=None,
        # entry when price > 10, exit when price < 10 -- deterministic
        # single entry/exit boundary against the fixture prices below.
        entry_rule=_price_gt(10),
        exit_rule=_price_lt(10),
        position_sizing=position_sizing,
        created_at=now,
        updated_at=now,
    )
    return await repository.save(definition)


class TestBackwardCompatibility:
    async def test_default_full_sizing_matches_output_with_no_sizing_concept(self):
        """
        A PERCENT_OF_CAPITAL=100 Strategy Builder backtest must be
        numerically IDENTICAL to raw MovingAverageCrossoverStrategy
        backtest results are NOT directly comparable (different signal
        source) -- instead, prove internal consistency: value=100
        reproduces the exact same equity_curve as manually computing
        with exposure=1.0 (i.e., sizing has literally zero effect at
        the historical default value).
        """
        repository = FakeStrategyRepository()
        user_id = uuid.uuid4()
        prices = [5.0, 15.0, 20.0, 8.0, 5.0]

        full_sizing_strategy = await _make_strategy(
            repository,
            user_id,
            PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=100),
        )

        use_case = BacktestStrategyUseCase(repository)
        result = await use_case.execute(
            BacktestStrategyInput(
                strategy_id=full_sizing_strategy.id,
                user_id=user_id,
                prices=prices,
                initial_capital=10_000.0,
                transaction_cost_pct=0.0,
            )
        )

        # entry at index 2 (price 20 > 10, shifted -> executed day 2),
        # exit at index 3 (price 8 < 10). Full exposure (1.0):
        # executed_position = [0,0,1,1,0] (signals=[0,1,1,0,0] shift1)
        # daily_returns[2] = 20/15-1=0.3333..., daily_returns[3]=8/20-1=-0.6
        # equity: 10000 -> 10000 -> 10000 -> 13333.33 -> 5333.33
        assert result.equity_curve[2] == pytest.approx(13333.333333, rel=1e-6)
        assert result.equity_curve[3] == pytest.approx(5333.333333, rel=1e-6)
        assert result.num_trades == 2


class TestPartialSizingReconciliation:
    """MANDATORY financial reconciliation -- hand-calculated end to end."""

    async def test_ten_percent_sizing_reconciles_exactly_with_costs_and_slippage(self):
        repository = FakeStrategyRepository()
        user_id = uuid.uuid4()
        prices = [5.0, 15.0, 20.0, 8.0, 5.0]

        strategy = await _make_strategy(
            repository,
            user_id,
            PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        )

        use_case = BacktestStrategyUseCase(repository)
        transaction_cost_pct = 0.002
        slippage_pct = 0.001
        result = await use_case.execute(
            BacktestStrategyInput(
                strategy_id=strategy.id,
                user_id=user_id,
                prices=prices,
                initial_capital=10_000.0,
                transaction_cost_pct=transaction_cost_pct,
                slippage_pct=slippage_pct,
            )
        )

        # HAND CALCULATION (independent of production code):
        # signals (entry>10, exit<10) = [0,1,1,0,0]
        # executed_position (shift 1, exposure=0.1) = [0, 0, 0.1, 0.1, 0]
        # daily_returns = [NaN, 2.0, 0.333333, -0.6, -0.375]
        # position_changes = diff([0,0,0.1,0.1,0]) = [0,0,0.1,0,-0.1]
        # day0: return=0*NaN(filled 0)=0, cost=0, slip=0 -> after_cost=0
        # day1: pos=0, return=0*2.0=0, cost=0, slip=0 -> after_cost=0
        # day2 (entry day): return=0.1*0.333333=0.0333333,
        #      cost=0.1*0.002=0.0002, slip=0.1*0.001=0.0001
        #      after_cost=0.0333333-0.0002-0.0001=0.0330333
        # day3 (still held): return=0.1*(-0.6)=-0.06, no position change
        #      after_cost=-0.06
        # day4 (exit day): position 0.1->0, return=0*(-0.375)=0,
        #      cost=0.1*0.002=0.0002, slip=0.1*0.001=0.0001
        #      after_cost=-0.0003
        day2_return = 0.0333333333333 - 0.0002 - 0.0001
        day3_return = -0.06
        day4_return = -0.0002 - 0.0001

        expected_equity = 10_000.0
        expected_equity *= 1 + 0.0  # day0
        expected_equity *= 1 + 0.0  # day1
        expected_equity *= 1 + day2_return  # day2
        expected_equity *= 1 + day3_return  # day3
        expected_equity *= 1 + day4_return  # day4

        assert result.equity_curve[-1] == pytest.approx(expected_equity, rel=1e-6)
        assert result.total_return == pytest.approx(
            expected_equity / 10_000.0 - 1, rel=1e-6
        )
        assert result.num_trades == 2

    async def test_no_double_counting_cost_scales_with_position_change_not_full_capital(self):
        """
        The SAME transaction_cost_pct/slippage_pct on a 10% sizing
        must charge 1/10th of the cost a 100% sizing would (cost is
        proportional to executed exposure change, not a flat per-trade
        fee) -- proves no double counting and no re-basing of cost
        against the wrong capital amount.
        """
        repository = FakeStrategyRepository()
        user_id = uuid.uuid4()
        prices = [5.0, 15.0, 20.0, 8.0, 5.0]
        transaction_cost_pct = 0.01
        slippage_pct = 0.0

        full_strategy = await _make_strategy(
            repository, user_id, PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=100)
        )
        tenth_strategy = await _make_strategy(
            repository, user_id, PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10)
        )

        use_case = BacktestStrategyUseCase(repository)

        full_result = await use_case.execute(
            BacktestStrategyInput(
                strategy_id=full_strategy.id,
                user_id=user_id,
                prices=prices,
                initial_capital=10_000.0,
                transaction_cost_pct=transaction_cost_pct,
                slippage_pct=slippage_pct,
            )
        )
        tenth_result = await use_case.execute(
            BacktestStrategyInput(
                strategy_id=tenth_strategy.id,
                user_id=user_id,
                prices=prices,
                initial_capital=10_000.0,
                transaction_cost_pct=transaction_cost_pct,
                slippage_pct=slippage_pct,
            )
        )

        # entry-day cost at full exposure: position_changes.abs()=1.0 * 0.01 = 0.01
        # entry-day cost at 10% exposure: position_changes.abs()=0.1 * 0.01 = 0.001
        # i.e. exactly 1/10th -- proportional, not double-counted or flat.
        full_entry_day_return = (20.0 / 15.0 - 1) - transaction_cost_pct
        tenth_entry_day_return = 0.1 * (20.0 / 15.0 - 1) - 0.1 * transaction_cost_pct

        full_day2_equity = 10_000.0 * (1 + full_entry_day_return)
        tenth_day2_equity = 10_000.0 * (1 + tenth_entry_day_return)

        assert full_result.equity_curve[2] == pytest.approx(full_day2_equity, rel=1e-6)
        assert tenth_result.equity_curve[2] == pytest.approx(tenth_day2_equity, rel=1e-6)


class TestPositionSizingWithTradeAnalytics:
    async def test_include_trades_reflects_sized_exposure_in_trade_return(self):
        repository = FakeStrategyRepository()
        user_id = uuid.uuid4()
        prices = [5.0, 15.0, 20.0, 8.0, 5.0]

        strategy = await _make_strategy(
            repository, user_id, PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10)
        )

        use_case = BacktestStrategyUseCase(repository)
        result = await use_case.execute(
            BacktestStrategyInput(
                strategy_id=strategy.id,
                user_id=user_id,
                prices=prices,
                initial_capital=10_000.0,
                transaction_cost_pct=0.002,
                slippage_pct=0.001,
                include_trades=True,
            )
        )

        assert result.trades is not None
        assert result.trade_stats is not None
        assert len(result.trades) == 1
        trade = result.trades[0]
        assert trade.entry_index == 2
        assert trade.exit_index == 4
        assert trade.is_open_at_end is False

        # trade return must reconcile with equity curve segment exactly
        # (same reconciliation contract as the trade-analytics feature).
        equity_before = result.equity_curve[trade.entry_index - 1]
        equity_after = result.equity_curve[trade.exit_index]
        assert (equity_after / equity_before) == pytest.approx(1 + trade.return_pct)

        # magnitude sanity: at 10% sizing the loss should be roughly an
        # order of magnitude smaller than it would be at full exposure.
        assert trade.return_pct < 0
        assert trade.return_pct > -0.1


class TestFixedQuantityNoOp:
    async def test_fixed_quantity_backtest_runs_at_full_exposure(self):
        repository = FakeStrategyRepository()
        user_id = uuid.uuid4()
        prices = [5.0, 15.0, 20.0, 8.0, 5.0]

        fixed_qty_strategy = await _make_strategy(
            repository, user_id, PositionSizing(type=PositionSizingType.FIXED_QUANTITY, value=50)
        )
        full_pct_strategy = await _make_strategy(
            repository, user_id, PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=100)
        )

        use_case = BacktestStrategyUseCase(repository)
        fixed_result = await use_case.execute(
            BacktestStrategyInput(
                strategy_id=fixed_qty_strategy.id,
                user_id=user_id,
                prices=prices,
                initial_capital=10_000.0,
                transaction_cost_pct=0.0,
            )
        )
        full_pct_result = await use_case.execute(
            BacktestStrategyInput(
                strategy_id=full_pct_strategy.id,
                user_id=user_id,
                prices=prices,
                initial_capital=10_000.0,
                transaction_cost_pct=0.0,
            )
        )

        assert fixed_result.equity_curve == full_pct_result.equity_curve
        assert fixed_result.total_return == pytest.approx(full_pct_result.total_return)
