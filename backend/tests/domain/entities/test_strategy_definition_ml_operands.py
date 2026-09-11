"""
Unit Tests: StrategyDefinition.uses_ml_operands() / ml_model_name()
"""

import uuid
from datetime import datetime

from app.domain.entities.ml_signal import MLSignalType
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
    StrategyDefinition,
)


def _indicator_condition() -> Condition:
    return Condition(
        left=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=20),
        operator=ComparisonOperator.GREATER_THAN,
        right=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=50),
    )


def _ml_signal_condition(model_name: str | None = None) -> Condition:
    return Condition(
        left=Operand(type=OperandType.ML_SIGNAL, model_name=model_name),
        operator=ComparisonOperator.EQUAL,
        right=Operand(type=OperandType.ML_SIGNAL_LITERAL, ml_signal_literal=MLSignalType.BUY),
    )


def _group(*conditions: Condition, groups: list[ConditionGroup] | None = None) -> ConditionGroup:
    return ConditionGroup(operator=LogicalOperator.AND, conditions=list(conditions), groups=groups or [])


def _make_definition(entry_rule: ConditionGroup, exit_rule: ConditionGroup | None = None) -> StrategyDefinition:
    now = datetime.now()
    return StrategyDefinition(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="Test",
        description="",
        symbol=None,
        timeframe=None,
        entry_rule=entry_rule,
        exit_rule=exit_rule or entry_rule,
        position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        created_at=now,
        updated_at=now,
    )


class TestUsesMlOperands:
    def test_returns_false_for_non_ml_strategy(self):
        definition = _make_definition(_group(_indicator_condition()))
        assert definition.uses_ml_operands() is False

    def test_returns_true_when_entry_rule_uses_ml_signal(self):
        definition = _make_definition(_group(_ml_signal_condition()))
        assert definition.uses_ml_operands() is True

    def test_returns_true_when_only_exit_rule_uses_ml(self):
        definition = _make_definition(
            entry_rule=_group(_indicator_condition()),
            exit_rule=_group(_ml_signal_condition()),
        )
        assert definition.uses_ml_operands() is True

    def test_returns_true_when_ml_operand_is_nested(self):
        inner = _group(_ml_signal_condition())
        outer = _group(_indicator_condition(), groups=[inner])
        definition = _make_definition(outer)
        assert definition.uses_ml_operands() is True


class TestMlModelName:
    def test_returns_none_when_no_ml_operands(self):
        definition = _make_definition(_group(_indicator_condition()))
        assert definition.ml_model_name() is None

    def test_returns_none_when_ml_operand_has_no_explicit_model_name(self):
        definition = _make_definition(_group(_ml_signal_condition(model_name=None)))
        assert definition.ml_model_name() is None

    def test_returns_explicit_model_name(self):
        definition = _make_definition(_group(_ml_signal_condition(model_name="my_model_v2")))
        assert definition.ml_model_name() == "my_model_v2"

    def test_returns_explicit_name_found_in_nested_group(self):
        inner = _group(_ml_signal_condition(model_name="nested_model"))
        outer = _group(_indicator_condition(), groups=[inner])
        definition = _make_definition(outer)
        assert definition.ml_model_name() == "nested_model"
