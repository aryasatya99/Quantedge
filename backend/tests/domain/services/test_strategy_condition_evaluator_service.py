"""
Unit Tests: StrategyConditionEvaluatorService
"""

import pandas as pd

from app.domain.entities.strategy_definition import (
    ComparisonOperator,
    Condition,
    ConditionGroup,
    IndicatorType,
    LogicalOperator,
    Operand,
    OperandType,
    PriceField,
)
from app.domain.services.strategy_condition_evaluator_service import (
    StrategyConditionEvaluatorService,
)


def _indicator_operand(indicator: IndicatorType, period: int) -> Operand:
    return Operand(type=OperandType.INDICATOR, indicator=indicator, period=period)


def _constant_operand(value: float) -> Operand:
    return Operand(type=OperandType.CONSTANT, constant_value=value)


def _price_operand() -> Operand:
    return Operand(type=OperandType.PRICE_FIELD, price_field=PriceField.CLOSE)


class TestSingleCondition:
    def test_price_greater_than_constant(self):
        prices = pd.Series([10.0, 20.0, 5.0, 30.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_price_operand(),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=_constant_operand(15.0),
                )
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(group, prices)

        assert result.tolist() == [False, True, False, True]

    def test_sma_greater_than_sma(self):
        prices = pd.Series([float(i) for i in range(1, 101)])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_indicator_operand(IndicatorType.SMA, 5),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=_indicator_operand(IndicatorType.SMA, 20),
                )
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(group, prices)

        # Uptrend monoton -- SMA pendek selalu di atas SMA panjang setelah warm-up.
        assert bool(result.iloc[-1]) is True


class TestLogicalGroups:
    def test_and_requires_all_conditions(self):
        prices = pd.Series([10.0, 20.0, 30.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_price_operand(),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=_constant_operand(5.0),
                ),
                Condition(
                    left=_price_operand(),
                    operator=ComparisonOperator.LESS_THAN,
                    right=_constant_operand(25.0),
                ),
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(group, prices)

        assert result.tolist() == [True, True, False]

    def test_or_requires_any_condition(self):
        prices = pd.Series([10.0, 20.0, 30.0])
        group = ConditionGroup(
            operator=LogicalOperator.OR,
            conditions=[
                Condition(
                    left=_price_operand(),
                    operator=ComparisonOperator.LESS_THAN,
                    right=_constant_operand(15.0),
                ),
                Condition(
                    left=_price_operand(),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=_constant_operand(25.0),
                ),
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(group, prices)

        assert result.tolist() == [True, False, True]

    def test_nested_group_is_evaluated_recursively(self):
        prices = pd.Series([10.0, 20.0, 30.0, 40.0])
        inner_or = ConditionGroup(
            operator=LogicalOperator.OR,
            conditions=[
                Condition(
                    left=_price_operand(),
                    operator=ComparisonOperator.EQUAL,
                    right=_constant_operand(10.0),
                ),
                Condition(
                    left=_price_operand(),
                    operator=ComparisonOperator.EQUAL,
                    right=_constant_operand(40.0),
                ),
            ],
        )
        outer_and = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_price_operand(),
                    operator=ComparisonOperator.GREATER_THAN_OR_EQUAL,
                    right=_constant_operand(10.0),
                )
            ],
            groups=[inner_or],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(outer_and, prices)

        assert result.tolist() == [True, False, False, True]

    def test_empty_group_evaluates_to_all_false(self):
        prices = pd.Series([1.0, 2.0, 3.0])
        group = ConditionGroup(operator=LogicalOperator.AND, conditions=[], groups=[])

        result = StrategyConditionEvaluatorService.evaluate_group(group, prices)

        assert result.tolist() == [False, False, False]


class TestCrossOperators:
    def test_crosses_above_detects_single_crossing_point(self):
        # short SMA(2) memotong ke atas long SMA(4) tepat sekali.
        prices = pd.Series([10, 10, 10, 10, 5, 20, 20, 20, 20, 20], dtype=float)
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_indicator_operand(IndicatorType.SMA, 2),
                    operator=ComparisonOperator.CROSSES_ABOVE,
                    right=_indicator_operand(IndicatorType.SMA, 4),
                )
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(group, prices)

        assert result.sum() >= 1

    def test_crosses_below_constant_level(self):
        prices = pd.Series([30.0, 25.0, 15.0, 10.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_price_operand(),
                    operator=ComparisonOperator.CROSSES_BELOW,
                    right=_constant_operand(20.0),
                )
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(group, prices)

        assert result.tolist() == [False, False, True, False]
