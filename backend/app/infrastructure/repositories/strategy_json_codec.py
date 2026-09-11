"""
Shared JSON Codec: StrategyJsonCodec

(De)serialisasi rekursif ConditionGroup/Operand/PositionSizing <-> dict
JSON-safe. Dipakai bersama oleh PostgreSQLStrategyRepository dan
FakeStrategyRepository (tests) supaya format JSON konsisten -- struktur
ini murni data (indicator/operator/angka), TIDAK PERNAH kode yang
dieksekusi.
"""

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
    PriceField,
)


class StrategyJsonCodec:
    """
    (De)serialisasi rekursif ConditionGroup/Operand/PositionSizing <-> dict
    JSON-safe. Dipakai bersama oleh PostgreSQLStrategyRepository dan
    FakeStrategyRepository (tests) supaya format JSON konsisten.
    """

    @staticmethod
    def group_to_dict(group: ConditionGroup) -> dict:
        return {
            "operator": group.operator.value,
            "conditions": [
                StrategyJsonCodec._condition_to_dict(c) for c in group.conditions
            ],
            "groups": [StrategyJsonCodec.group_to_dict(g) for g in group.groups],
        }

    @staticmethod
    def group_from_dict(data: dict) -> ConditionGroup:
        return ConditionGroup(
            operator=LogicalOperator(data["operator"]),
            conditions=[
                StrategyJsonCodec._condition_from_dict(c) for c in data.get("conditions", [])
            ],
            groups=[StrategyJsonCodec.group_from_dict(g) for g in data.get("groups", [])],
        )

    @staticmethod
    def _condition_to_dict(condition: Condition) -> dict:
        return {
            "left": StrategyJsonCodec._operand_to_dict(condition.left),
            "operator": condition.operator.value,
            "right": StrategyJsonCodec._operand_to_dict(condition.right),
        }

    @staticmethod
    def _condition_from_dict(data: dict) -> Condition:
        return Condition(
            left=StrategyJsonCodec._operand_from_dict(data["left"]),
            operator=ComparisonOperator(data["operator"]),
            right=StrategyJsonCodec._operand_from_dict(data["right"]),
        )

    @staticmethod
    def _operand_to_dict(operand: Operand) -> dict:
        return {
            "type": operand.type.value,
            "indicator": operand.indicator.value if operand.indicator else None,
            "period": operand.period,
            "price_field": operand.price_field.value if operand.price_field else None,
            "constant_value": operand.constant_value,
            "ml_signal_literal": (
                operand.ml_signal_literal.value if operand.ml_signal_literal else None
            ),
            "model_name": operand.model_name,
        }

    @staticmethod
    def _operand_from_dict(data: dict) -> Operand:
        return Operand(
            type=OperandType(data["type"]),
            indicator=IndicatorType(data["indicator"]) if data.get("indicator") else None,
            period=data.get("period"),
            price_field=PriceField(data["price_field"]) if data.get("price_field") else None,
            constant_value=data.get("constant_value"),
            ml_signal_literal=(
                MLSignalType(data["ml_signal_literal"]) if data.get("ml_signal_literal") else None
            ),
            model_name=data.get("model_name"),
        )

    @staticmethod
    def position_sizing_to_dict(position_sizing: PositionSizing) -> dict:
        return {"type": position_sizing.type.value, "value": position_sizing.value}

    @staticmethod
    def position_sizing_from_dict(data: dict) -> PositionSizing:
        return PositionSizing(type=PositionSizingType(data["type"]), value=data["value"])
