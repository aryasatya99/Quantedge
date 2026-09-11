"""
Presentation Mapper: Strategy schema <-> domain

Konversi murni struktural antara Pydantic schema (validated request/
response) dan domain dataclass (ConditionGroup/Operand/dst) -- TIDAK
ada logika bisnis di sini, hanya pemetaan field, sama seperti pola
`**result.__dict__` yang dipakai router lain di project ini untuk
struktur flat. Struktur bersarang (ConditionGroup) butuh mapper
eksplisit karena Pydantic model bukan dataclass yang sama persis.
"""

from app.domain.entities.strategy_definition import Condition, ConditionGroup, Operand, PositionSizing
from app.presentation.schemas.strategy_schema import (
    ConditionGroupSchema,
    ConditionSchema,
    OperandSchema,
    PositionSizingSchema,
)


def operand_schema_to_domain(schema: OperandSchema) -> Operand:
    return Operand(
        type=schema.type,
        indicator=schema.indicator,
        period=schema.period,
        price_field=schema.price_field,
        constant_value=schema.constant_value,
        ml_signal_literal=schema.ml_signal_literal,
        model_name=schema.model_name,
    )


def condition_schema_to_domain(schema: ConditionSchema) -> Condition:
    return Condition(
        left=operand_schema_to_domain(schema.left),
        operator=schema.operator,
        right=operand_schema_to_domain(schema.right),
    )


def group_schema_to_domain(schema: ConditionGroupSchema) -> ConditionGroup:
    return ConditionGroup(
        operator=schema.operator,
        conditions=[condition_schema_to_domain(c) for c in schema.conditions],
        groups=[group_schema_to_domain(g) for g in schema.groups],
    )


def position_sizing_schema_to_domain(schema: PositionSizingSchema) -> PositionSizing:
    return PositionSizing(type=schema.type, value=schema.value)


def operand_domain_to_dict(operand: Operand) -> dict:
    return {
        "type": operand.type,
        "indicator": operand.indicator,
        "period": operand.period,
        "price_field": operand.price_field,
        "constant_value": operand.constant_value,
        "ml_signal_literal": operand.ml_signal_literal,
        "model_name": operand.model_name,
    }


def condition_domain_to_dict(condition: Condition) -> dict:
    return {
        "left": operand_domain_to_dict(condition.left),
        "operator": condition.operator,
        "right": operand_domain_to_dict(condition.right),
    }


def group_domain_to_dict(group: ConditionGroup) -> dict:
    return {
        "operator": group.operator,
        "conditions": [condition_domain_to_dict(c) for c in group.conditions],
        "groups": [group_domain_to_dict(g) for g in group.groups],
    }


def position_sizing_domain_to_dict(position_sizing: PositionSizing) -> dict:
    return {"type": position_sizing.type, "value": position_sizing.value}
