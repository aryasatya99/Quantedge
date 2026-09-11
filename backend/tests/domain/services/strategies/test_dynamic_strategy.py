"""
Unit Tests: DynamicStrategy (Strategy Adapter)
"""

import uuid
from datetime import datetime

import pandas as pd
import pytest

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
from app.domain.services.strategies.base_strategy import Strategy
from app.domain.services.strategies.dynamic_strategy import DynamicStrategy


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


def _make_definition(
    entry_rule: ConditionGroup,
    exit_rule: ConditionGroup,
    position_sizing: PositionSizing | None = None,
) -> StrategyDefinition:
    now = datetime.now()
    return StrategyDefinition(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="Test Strategy",
        description="",
        symbol=None,
        timeframe=None,
        entry_rule=entry_rule,
        exit_rule=exit_rule,
        position_sizing=position_sizing
        or PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=100),
        created_at=now,
        updated_at=now,
    )


class TestDynamicStrategyIsAStrategy:
    def test_dynamic_strategy_implements_strategy_interface(self):
        definition = _make_definition(_price_gt(100), _price_lt(50))

        strategy = DynamicStrategy(definition)

        assert isinstance(strategy, Strategy)


class TestSignalGeneration:
    def test_enters_long_when_entry_condition_true(self):
        prices = pd.Series([5.0, 15.0, 15.0, 15.0])
        definition = _make_definition(entry_rule=_price_gt(10), exit_rule=_price_lt(0))

        signals = DynamicStrategy(definition).generate_signals(prices)

        assert signals.tolist() == [0, 1, 1, 1]

    def test_exits_to_flat_when_exit_condition_true(self):
        prices = pd.Series([15.0, 15.0, 5.0, 5.0])
        definition = _make_definition(entry_rule=_price_gt(10), exit_rule=_price_lt(10))

        signals = DynamicStrategy(definition).generate_signals(prices)

        assert signals.tolist() == [1, 1, 0, 0]

    def test_never_enters_if_entry_condition_never_true(self):
        prices = pd.Series([1.0, 2.0, 3.0])
        definition = _make_definition(entry_rule=_price_gt(1000), exit_rule=_price_lt(0))

        signals = DynamicStrategy(definition).generate_signals(prices)

        assert signals.tolist() == [0, 0, 0]

    def test_signal_only_takes_values_0_or_1_never_short(self):
        prices = pd.Series([5.0, 15.0, 5.0, 15.0, 5.0])
        definition = _make_definition(entry_rule=_price_gt(10), exit_rule=_price_lt(10))

        signals = DynamicStrategy(definition).generate_signals(prices)

        assert set(signals.unique().tolist()).issubset({0, 1})

    def test_re_entry_after_exit_is_possible(self):
        prices = pd.Series([15.0, 5.0, 15.0])
        definition = _make_definition(entry_rule=_price_gt(10), exit_rule=_price_lt(10))

        signals = DynamicStrategy(definition).generate_signals(prices)

        assert signals.tolist() == [1, 0, 1]


class TestPositionSizing:
    def test_percent_of_capital_100_matches_pre_sizing_default_behavior(self):
        prices = pd.Series([5.0, 15.0, 15.0, 15.0])
        definition = _make_definition(
            entry_rule=_price_gt(10),
            exit_rule=_price_lt(0),
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=100),
        )

        signals = DynamicStrategy(definition).generate_signals(prices)

        assert signals.tolist() == [0.0, 1.0, 1.0, 1.0]

    def test_percent_of_capital_omitted_default_equals_explicit_100(self):
        """position_sizing is mandatory in StrategyDefinition -- 'omitted' means
        the schema-level default of value=100, proven equal to explicit 100 here."""
        prices = pd.Series([5.0, 15.0, 15.0, 15.0])
        default_definition = _make_definition(entry_rule=_price_gt(10), exit_rule=_price_lt(0))
        explicit_definition = _make_definition(
            entry_rule=_price_gt(10),
            exit_rule=_price_lt(0),
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=100),
        )

        default_signals = DynamicStrategy(default_definition).generate_signals(prices)
        explicit_signals = DynamicStrategy(explicit_definition).generate_signals(prices)

        assert default_signals.tolist() == explicit_signals.tolist()

    def test_percent_of_capital_partial_sizing_scales_exposure_exactly(self):
        prices = pd.Series([5.0, 15.0, 15.0, 15.0])
        definition = _make_definition(
            entry_rule=_price_gt(10),
            exit_rule=_price_lt(0),
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        )

        signals = DynamicStrategy(definition).generate_signals(prices)

        assert signals.tolist() == [0.0, 0.1, 0.1, 0.1]

    def test_percent_of_capital_minimum_valid_value(self):
        prices = pd.Series([5.0, 15.0, 15.0])
        definition = _make_definition(
            entry_rule=_price_gt(10),
            exit_rule=_price_lt(0),
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=0.01),
        )

        signals = DynamicStrategy(definition).generate_signals(prices)

        assert signals.tolist() == pytest.approx([0.0, 0.0001, 0.0001])

    def test_percent_of_capital_maximum_valid_value(self):
        prices = pd.Series([5.0, 15.0, 15.0])
        definition = _make_definition(
            entry_rule=_price_gt(10),
            exit_rule=_price_lt(0),
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=100),
        )

        signals = DynamicStrategy(definition).generate_signals(prices)

        assert signals.tolist() == [0.0, 1.0, 1.0]

    def test_fixed_quantity_stays_full_exposure_unsupported_by_design(self):
        """FIXED_QUANTITY is NOT consumed by the return-based engine -- documented
        limitation, backtest runs at full exposure exactly as before sizing existed."""
        prices = pd.Series([5.0, 15.0, 15.0, 15.0])
        definition = _make_definition(
            entry_rule=_price_gt(10),
            exit_rule=_price_lt(0),
            position_sizing=PositionSizing(type=PositionSizingType.FIXED_QUANTITY, value=50),
        )

        signals = DynamicStrategy(definition).generate_signals(prices)

        assert signals.tolist() == [0.0, 1.0, 1.0, 1.0]

    def test_no_signal_stays_flat_regardless_of_sizing_value(self):
        """position_sizing cannot express zero exposure directly (value must be >0,
        validated by StrategyValidationService) -- flat/no-exposure only comes from
        entry/exit rules never firing, verified here."""
        prices = pd.Series([1.0, 2.0, 3.0])
        definition = _make_definition(
            entry_rule=_price_gt(1000),
            exit_rule=_price_lt(0),
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        )

        signals = DynamicStrategy(definition).generate_signals(prices)

        assert signals.tolist() == [0.0, 0.0, 0.0]
