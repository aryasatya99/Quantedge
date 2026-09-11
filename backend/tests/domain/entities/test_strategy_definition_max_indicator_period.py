"""
Unit Tests: StrategyDefinition.max_indicator_period()
"""

import uuid
from datetime import datetime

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
    PriceField,
    StrategyDefinition,
)


def _indicator(period: int) -> Operand:
    return Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=period)


def _constant(value: float = 1.0) -> Operand:
    return Operand(type=OperandType.CONSTANT, constant_value=value)


def _price() -> Operand:
    return Operand(type=OperandType.PRICE_FIELD, price_field=PriceField.CLOSE)


def _make_definition(entry_rule: ConditionGroup, exit_rule: ConditionGroup) -> StrategyDefinition:
    now = datetime.now()
    return StrategyDefinition(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="Test",
        description="",
        symbol=None,
        timeframe=None,
        entry_rule=entry_rule,
        exit_rule=exit_rule,
        position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        created_at=now,
        updated_at=now,
    )


class TestMaxIndicatorPeriod:
    def test_returns_largest_period_across_entry_and_exit(self):
        entry = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[Condition(left=_indicator(20), operator=ComparisonOperator.GREATER_THAN, right=_indicator(50))],
        )
        exit_rule = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[Condition(left=_indicator(200), operator=ComparisonOperator.LESS_THAN, right=_constant())],
        )

        definition = _make_definition(entry, exit_rule)

        assert definition.max_indicator_period() == 200

    def test_returns_zero_when_no_indicators_used(self):
        entry = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[Condition(left=_price(), operator=ComparisonOperator.GREATER_THAN, right=_constant(100))],
        )
        exit_rule = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[Condition(left=_price(), operator=ComparisonOperator.LESS_THAN, right=_constant(50))],
        )

        definition = _make_definition(entry, exit_rule)

        assert definition.max_indicator_period() == 0

    def test_considers_nested_groups(self):
        inner = ConditionGroup(
            operator=LogicalOperator.OR,
            conditions=[Condition(left=_indicator(150), operator=ComparisonOperator.GREATER_THAN, right=_constant())],
        )
        entry = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[Condition(left=_indicator(20), operator=ComparisonOperator.GREATER_THAN, right=_indicator(50))],
            groups=[inner],
        )
        exit_rule = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[Condition(left=_price(), operator=ComparisonOperator.LESS_THAN, right=_constant())],
        )

        definition = _make_definition(entry, exit_rule)

        assert definition.max_indicator_period() == 150
