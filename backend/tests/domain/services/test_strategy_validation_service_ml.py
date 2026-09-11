"""
Unit Tests: StrategyValidationService -- ML operand validation
"""

import uuid
from datetime import datetime

import pytest

from app.domain.entities.ml_signal import MLSignalType
from app.domain.entities.strategy_definition import (
    ComparisonOperator,
    Condition,
    ConditionGroup,
    LogicalOperator,
    Operand,
    OperandType,
    PositionSizing,
    PositionSizingType,
    StrategyDefinition,
)
from app.domain.exceptions.domain_exceptions import StrategyValidationError
from app.domain.services.strategy_validation_service import StrategyValidationService


def _ml_signal_condition(model_name: str | None = None, signal=MLSignalType.BUY) -> Condition:
    return Condition(
        left=Operand(type=OperandType.ML_SIGNAL, model_name=model_name),
        operator=ComparisonOperator.EQUAL,
        right=Operand(type=OperandType.ML_SIGNAL_LITERAL, ml_signal_literal=signal),
    )


def _ml_probability_condition(
    model_name: str | None = None,
    operator=ComparisonOperator.GREATER_THAN,
    threshold: float = 0.65,
) -> Condition:
    return Condition(
        left=Operand(type=OperandType.ML_PROBABILITY, model_name=model_name),
        operator=operator,
        right=Operand(type=OperandType.CONSTANT, constant_value=threshold),
    )


def _group(condition: Condition) -> ConditionGroup:
    return ConditionGroup(operator=LogicalOperator.AND, conditions=[condition])


def _make_definition(entry_rule: ConditionGroup, exit_rule: ConditionGroup | None = None) -> StrategyDefinition:
    now = datetime.now()
    return StrategyDefinition(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="ML Strategy",
        description="",
        symbol="AAPL",
        timeframe=None,
        entry_rule=entry_rule,
        exit_rule=exit_rule or entry_rule,
        position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        created_at=now,
        updated_at=now,
    )


class TestMLSignalOperandValidation:
    def test_valid_ml_signal_condition_passes(self):
        StrategyValidationService.validate(_make_definition(_group(_ml_signal_condition())))

    def test_ml_signal_with_valid_model_name_passes(self):
        StrategyValidationService.validate(
            _make_definition(_group(_ml_signal_condition(model_name="xgboost_signal_v1")))
        )

    def test_ml_signal_literal_missing_value_rejected(self):
        condition = Condition(
            left=Operand(type=OperandType.ML_SIGNAL),
            operator=ComparisonOperator.EQUAL,
            right=Operand(type=OperandType.ML_SIGNAL_LITERAL, ml_signal_literal=None),
        )
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(_group(condition)))

    def test_ml_signal_with_greater_than_operator_rejected(self):
        condition = Condition(
            left=Operand(type=OperandType.ML_SIGNAL),
            operator=ComparisonOperator.GREATER_THAN,
            right=Operand(type=OperandType.ML_SIGNAL_LITERAL, ml_signal_literal=MLSignalType.BUY),
        )
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(_group(condition)))

    def test_ml_signal_with_crosses_above_rejected(self):
        condition = Condition(
            left=Operand(type=OperandType.ML_SIGNAL),
            operator=ComparisonOperator.CROSSES_ABOVE,
            right=Operand(type=OperandType.ML_SIGNAL_LITERAL, ml_signal_literal=MLSignalType.BUY),
        )
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(_group(condition)))

    def test_ml_signal_literal_without_ml_signal_partner_rejected(self):
        """ML_SIGNAL_LITERAL compared against another literal (no live ML_SIGNAL operand) is meaningless."""
        condition = Condition(
            left=Operand(type=OperandType.ML_SIGNAL_LITERAL, ml_signal_literal=MLSignalType.BUY),
            operator=ComparisonOperator.EQUAL,
            right=Operand(type=OperandType.ML_SIGNAL_LITERAL, ml_signal_literal=MLSignalType.SELL),
        )
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(_group(condition)))

    def test_model_name_with_invalid_characters_rejected(self):
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(
                _make_definition(_group(_ml_signal_condition(model_name="model; DROP TABLE")))
            )

    def test_model_name_too_long_rejected(self):
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(
                _make_definition(_group(_ml_signal_condition(model_name="x" * 65)))
            )

    def test_empty_model_name_rejected(self):
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(
                _make_definition(_group(_ml_signal_condition(model_name="")))
            )


class TestMLProbabilityOperandValidation:
    def test_valid_ml_probability_condition_passes(self):
        StrategyValidationService.validate(_make_definition(_group(_ml_probability_condition())))

    def test_ml_probability_with_equal_operator_rejected(self):
        condition = _ml_probability_condition(operator=ComparisonOperator.EQUAL, threshold=0.5)
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(_group(condition)))

    def test_ml_probability_with_crosses_below_rejected(self):
        condition = _ml_probability_condition(
            operator=ComparisonOperator.CROSSES_BELOW, threshold=0.5
        )
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(_group(condition)))

    def test_ml_probability_compared_against_indicator_rejected(self):
        from app.domain.entities.strategy_definition import IndicatorType

        condition = Condition(
            left=Operand(type=OperandType.ML_PROBABILITY),
            operator=ComparisonOperator.GREATER_THAN,
            right=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=20),
        )
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(_group(condition)))

    def test_ml_probability_threshold_above_one_rejected(self):
        condition = _ml_probability_condition(threshold=1.5)
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(_group(condition)))

    def test_ml_probability_threshold_below_zero_rejected(self):
        condition = _ml_probability_condition(threshold=-0.1)
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(_group(condition)))

    def test_ml_probability_threshold_at_boundaries_accepted(self):
        StrategyValidationService.validate(
            _make_definition(_group(_ml_probability_condition(threshold=0.0)))
        )
        StrategyValidationService.validate(
            _make_definition(_group(_ml_probability_condition(threshold=1.0)))
        )

    def test_nan_constant_rejected(self):
        condition = _ml_probability_condition(threshold=float("nan"))
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(_group(condition)))

    def test_infinity_constant_rejected(self):
        condition = _ml_probability_condition(threshold=float("inf"))
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(_make_definition(_group(condition)))


class TestSingleModelNamePerStrategy:
    def test_same_model_name_across_entry_and_exit_passes(self):
        StrategyValidationService.validate(
            _make_definition(
                entry_rule=_group(_ml_signal_condition(model_name="v1")),
                exit_rule=_group(_ml_probability_condition(model_name="v1")),
            )
        )

    def test_different_model_names_across_entry_and_exit_rejected(self):
        with pytest.raises(StrategyValidationError):
            StrategyValidationService.validate(
                _make_definition(
                    entry_rule=_group(_ml_signal_condition(model_name="v1")),
                    exit_rule=_group(_ml_probability_condition(model_name="v2")),
                )
            )

    def test_unset_model_name_mixed_with_explicit_name_passes(self):
        """None (default model) alongside one explicit name is unambiguous -- not a conflict."""
        StrategyValidationService.validate(
            _make_definition(
                entry_rule=_group(_ml_signal_condition(model_name=None)),
                exit_rule=_group(_ml_probability_condition(model_name="v1")),
            )
        )


class TestExistingNonMLStrategiesStillValidate:
    def test_regular_indicator_strategy_still_passes(self):
        from app.domain.entities.strategy_definition import IndicatorType

        condition = Condition(
            left=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=20),
            operator=ComparisonOperator.GREATER_THAN,
            right=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=50),
        )
        StrategyValidationService.validate(_make_definition(_group(condition)))
