"""
Unit Tests: StrategyConditionEvaluatorService -- ML_SIGNAL / ML_PROBABILITY operands

Semua nilai ML di sini adalah MLStrategyContext yang dibuat manual
(deterministik) -- TIDAK PERNAH memanggil ML Signal Engine sungguhan
dari test domain layer ini (itu tanggung jawab
BacktestStrategyFromHistoricalDataUseCase, diuji terpisah).
"""

import pandas as pd
import pytest

from app.domain.entities.ml_signal import MLSignalType
from app.domain.entities.ml_strategy_context import MLStrategyContext
from app.domain.entities.strategy_definition import (
    ComparisonOperator,
    Condition,
    ConditionGroup,
    LogicalOperator,
    Operand,
    OperandType,
    PriceField,
)
from app.domain.exceptions.domain_exceptions import MLContextRequiredError
from app.domain.services.strategy_condition_evaluator_service import (
    StrategyConditionEvaluatorService,
)


def _ml_signal_operand() -> Operand:
    return Operand(type=OperandType.ML_SIGNAL)


def _ml_signal_literal(signal: MLSignalType) -> Operand:
    return Operand(type=OperandType.ML_SIGNAL_LITERAL, ml_signal_literal=signal)


def _ml_probability_operand() -> Operand:
    return Operand(type=OperandType.ML_PROBABILITY)


def _constant(value: float) -> Operand:
    return Operand(type=OperandType.CONSTANT, constant_value=value)


def _context(signal: MLSignalType, probability: float) -> MLStrategyContext:
    return MLStrategyContext(signal=signal, probability_up=probability, model_name="xgboost_signal_v1")


class TestMLSignalEquality:
    def test_ml_signal_equals_buy_true_for_all_bars_when_context_is_buy(self):
        prices = pd.Series([100.0, 101.0, 102.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_ml_signal_operand(),
                    operator=ComparisonOperator.EQUAL,
                    right=_ml_signal_literal(MLSignalType.BUY),
                )
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(
            group, prices, _context(MLSignalType.BUY, 0.8)
        )

        assert result.tolist() == [True, True, True]

    def test_ml_signal_equals_buy_false_when_context_is_sell(self):
        prices = pd.Series([100.0, 101.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_ml_signal_operand(),
                    operator=ComparisonOperator.EQUAL,
                    right=_ml_signal_literal(MLSignalType.BUY),
                )
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(
            group, prices, _context(MLSignalType.SELL, 0.1)
        )

        assert result.tolist() == [False, False]

    def test_ml_signal_not_equal_sell(self):
        prices = pd.Series([100.0, 101.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_ml_signal_operand(),
                    operator=ComparisonOperator.NOT_EQUAL,
                    right=_ml_signal_literal(MLSignalType.SELL),
                )
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(
            group, prices, _context(MLSignalType.BUY, 0.9)
        )

        assert result.tolist() == [True, True]


class TestMLProbabilityComparisons:
    def test_probability_greater_than_threshold(self):
        prices = pd.Series([100.0, 101.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_ml_probability_operand(),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=_constant(0.65),
                )
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(
            group, prices, _context(MLSignalType.BUY, 0.7)
        )

        assert result.tolist() == [True, True]

    def test_probability_below_threshold_is_false(self):
        prices = pd.Series([100.0, 101.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_ml_probability_operand(),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=_constant(0.65),
                )
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(
            group, prices, _context(MLSignalType.HOLD, 0.5)
        )

        assert result.tolist() == [False, False]

    def test_probability_greater_than_or_equal(self):
        prices = pd.Series([100.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_ml_probability_operand(),
                    operator=ComparisonOperator.GREATER_THAN_OR_EQUAL,
                    right=_constant(0.7),
                )
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(
            group, prices, _context(MLSignalType.BUY, 0.7)
        )

        assert result.tolist() == [True]


class TestMissingContext:
    def test_ml_signal_without_context_raises(self):
        prices = pd.Series([100.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_ml_signal_operand(),
                    operator=ComparisonOperator.EQUAL,
                    right=_ml_signal_literal(MLSignalType.BUY),
                )
            ],
        )

        with pytest.raises(MLContextRequiredError):
            StrategyConditionEvaluatorService.evaluate_group(group, prices, None)

    def test_ml_probability_without_context_raises(self):
        prices = pd.Series([100.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_ml_probability_operand(),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=_constant(0.5),
                )
            ],
        )

        with pytest.raises(MLContextRequiredError):
            StrategyConditionEvaluatorService.evaluate_group(group, prices, None)


class TestMLCombinedWithNonMLConditions:
    def test_ml_probability_and_price_condition(self):
        prices = pd.Series([10.0, 20.0, 30.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_ml_probability_operand(),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=_constant(0.6),
                ),
                Condition(
                    left=Operand(type=OperandType.PRICE_FIELD, price_field=PriceField.CLOSE),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=_constant(15.0),
                ),
            ],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(
            group, prices, _context(MLSignalType.BUY, 0.7)
        )

        assert result.tolist() == [False, True, True]

    def test_ml_signal_in_nested_or_group(self):
        prices = pd.Series([10.0, 20.0])
        inner = ConditionGroup(
            operator=LogicalOperator.OR,
            conditions=[
                Condition(
                    left=_ml_signal_operand(),
                    operator=ComparisonOperator.EQUAL,
                    right=_ml_signal_literal(MLSignalType.BUY),
                )
            ],
        )
        outer = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[],
            groups=[inner],
        )

        result = StrategyConditionEvaluatorService.evaluate_group(
            outer, prices, _context(MLSignalType.BUY, 0.9)
        )

        assert result.tolist() == [True, True]

    def test_existing_non_ml_conditions_unaffected_by_ml_context_param(self):
        """Regression: passing an ml_context to a strategy with NO ML operands must not change anything."""
        prices = pd.Series([10.0, 20.0, 5.0, 30.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=Operand(type=OperandType.CONSTANT, constant_value=15.0),
                    operator=ComparisonOperator.LESS_THAN,
                    right=Operand(type=OperandType.PRICE_FIELD, price_field=PriceField.CLOSE),
                )
            ],
        )

        without_context = StrategyConditionEvaluatorService.evaluate_group(group, prices)
        with_context = StrategyConditionEvaluatorService.evaluate_group(
            group, prices, _context(MLSignalType.BUY, 0.99)
        )

        assert without_context.tolist() == with_context.tolist() == [False, True, False, True]


class TestConstantNanInfinityRejection:
    def test_nan_constant_rejected(self):
        prices = pd.Series([1.0, 2.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_ml_probability_operand(),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=Operand(type=OperandType.CONSTANT, constant_value=float("nan")),
                )
            ],
        )

        with pytest.raises(ValueError):
            StrategyConditionEvaluatorService.evaluate_group(
                group, prices, _context(MLSignalType.BUY, 0.7)
            )

    def test_infinity_constant_rejected(self):
        prices = pd.Series([1.0, 2.0])
        group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=_ml_probability_operand(),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=Operand(type=OperandType.CONSTANT, constant_value=float("inf")),
                )
            ],
        )

        with pytest.raises(ValueError):
            StrategyConditionEvaluatorService.evaluate_group(
                group, prices, _context(MLSignalType.BUY, 0.7)
            )
