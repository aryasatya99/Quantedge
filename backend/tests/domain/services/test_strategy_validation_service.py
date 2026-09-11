"""
Unit Tests: StrategyValidationService
"""

import uuid
from datetime import datetime

import pytest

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
from app.domain.exceptions.domain_exceptions import StrategyValidationError
from app.domain.services.strategy_validation_service import StrategyValidationService


def _valid_condition() -> Condition:
    return Condition(
        left=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=20),
        operator=ComparisonOperator.GREATER_THAN,
        right=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=50),
    )


def _valid_group() -> ConditionGroup:
    return ConditionGroup(operator=LogicalOperator.AND, conditions=[_valid_condition()])


def _make_definition(**overrides) -> StrategyDefinition:
    now = datetime.now()
    defaults = dict(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="Golden Cross",
        description="",
        symbol=None,
        timeframe=None,
        entry_rule=_valid_group(),
        exit_rule=_valid_group(),
        position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        created_at=now,
        updated_at=now,
    )
    defaults.update(overrides)
    return StrategyDefinition(**defaults)


class TestValidStrategy:
    def test_valid_strategy_passes(self):
        StrategyValidationService.validate(_make_definition())


class TestNameValidation:
    def test_empty_name_is_rejected(self):
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(name=""))

    def test_whitespace_only_name_is_rejected(self):
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(name="   "))

    def test_name_over_max_length_is_rejected(self):
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(name="A" * 101))


class TestIndicatorPeriodValidation:
    def test_period_zero_is_rejected(self):
        bad_group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=0),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=Operand(type=OperandType.CONSTANT, constant_value=1.0),
                )
            ],
        )
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(entry_rule=bad_group))

    def test_negative_period_is_rejected(self):
        bad_group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.RSI, period=-5),
                    operator=ComparisonOperator.LESS_THAN,
                    right=Operand(type=OperandType.CONSTANT, constant_value=30.0),
                )
            ],
        )
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(entry_rule=bad_group))

    def test_period_over_max_is_rejected(self):
        bad_group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=99999),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=Operand(type=OperandType.CONSTANT, constant_value=1.0),
                )
            ],
        )
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(entry_rule=bad_group))


class TestPositionSizingValidation:
    def test_negative_position_size_is_rejected(self):
        bad_sizing = PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=-10)
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(position_sizing=bad_sizing))

    def test_zero_position_size_is_rejected(self):
        bad_sizing = PositionSizing(type=PositionSizingType.FIXED_QUANTITY, value=0)
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(position_sizing=bad_sizing))

    def test_percent_of_capital_over_100_is_rejected(self):
        bad_sizing = PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=150)
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(position_sizing=bad_sizing))

    def test_fixed_quantity_over_100_is_allowed(self):
        sizing = PositionSizing(type=PositionSizingType.FIXED_QUANTITY, value=500)
        StrategyValidationService.validate(_make_definition(position_sizing=sizing))


class TestEmptyConditions:
    def test_empty_entry_rule_is_rejected(self):
        empty_group = ConditionGroup(operator=LogicalOperator.AND, conditions=[], groups=[])
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(entry_rule=empty_group))

    def test_empty_exit_rule_is_rejected(self):
        empty_group = ConditionGroup(operator=LogicalOperator.AND, conditions=[], groups=[])
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(exit_rule=empty_group))


class TestNestedConditions:
    def test_nested_group_within_depth_limit_is_valid(self):
        depth_2 = ConditionGroup(operator=LogicalOperator.OR, conditions=[_valid_condition()])
        depth_1 = ConditionGroup(
            operator=LogicalOperator.AND, conditions=[_valid_condition()], groups=[depth_2]
        )
        StrategyValidationService.validate(_make_definition(entry_rule=depth_1))

    def test_excessively_deep_nesting_is_rejected(self):
        deepest = ConditionGroup(operator=LogicalOperator.AND, conditions=[_valid_condition()])
        depth_4 = ConditionGroup(operator=LogicalOperator.AND, groups=[deepest])
        depth_3 = ConditionGroup(operator=LogicalOperator.AND, groups=[depth_4])
        depth_2 = ConditionGroup(operator=LogicalOperator.AND, groups=[depth_3])
        depth_1 = ConditionGroup(operator=LogicalOperator.AND, groups=[depth_2])

        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(entry_rule=depth_1))


class TestOperandValidation:
    def test_constant_operand_without_value_is_rejected(self):
        bad_group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=Operand(type=OperandType.PRICE_FIELD, price_field=PriceField.CLOSE),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=Operand(type=OperandType.CONSTANT, constant_value=None),
                )
            ],
        )
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(entry_rule=bad_group))

    def test_indicator_operand_without_indicator_is_rejected(self):
        bad_group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=Operand(type=OperandType.INDICATOR, indicator=None, period=20),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=Operand(type=OperandType.CONSTANT, constant_value=1.0),
                )
            ],
        )
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(entry_rule=bad_group))
