"""
Domain Service: StrategyValidationService

Validasi server-side WAJIB untuk setiap StrategyDefinition sebelum
disimpan atau di-backtest -- validasi Flutter TIDAK PERNAH dipercaya
sendirian (lihat brief task bagian Security). Karena StrategyDefinition
hanya berisi enum & angka (bukan kode), validasi di sini cukup untuk
memastikan tidak ada nilai yang tidak masuk akal (period <= 0, position
size negatif, dst) -- tidak ada risiko eksekusi kode karena memang
tidak ada kode yang dieksekusi sama sekali.

Operand ML_SIGNAL/ML_PROBABILITY divalidasi dengan prinsip yang SAMA:
model_name (kalau ada) HARUS berupa string bounded dengan charset
whitelist (bukan ekspresi/kode), operator yang dipasangkan HARUS masuk
akal secara semantik (mis. ML_SIGNAL cuma boleh EQUAL/NOT_EQUAL
terhadap ML_SIGNAL_LITERAL, BUKAN CROSSES_ABOVE), dan SATU strategi
tidak boleh mereferensikan lebih dari satu model_name berbeda
(ambiguous -- backtest cuma resolve SATU MLStrategyContext).
"""

from app.domain.entities.ml_signal import MLSignalType
from app.domain.entities.strategy_definition import (
    ComparisonOperator,
    Condition,
    ConditionGroup,
    IndicatorType,
    Operand,
    OperandType,
    PositionSizing,
    PositionSizingType,
    PriceField,
    StrategyDefinition,
)
from app.domain.exceptions.domain_exceptions import StrategyValidationError

MAX_NAME_LENGTH = 100
MAX_DESCRIPTION_LENGTH = 1000
MAX_INDICATOR_PERIOD = 500
MIN_INDICATOR_PERIOD = 1
MAX_NESTING_DEPTH = 3
MAX_PERCENT_OF_CAPITAL = 100.0
MAX_MODEL_NAME_LENGTH = 64
_MODEL_NAME_ALLOWED_CHARS = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
)
_ML_SIGNAL_ALLOWED_OPERATORS = (ComparisonOperator.EQUAL, ComparisonOperator.NOT_EQUAL)
_ML_PROBABILITY_ALLOWED_OPERATORS = (
    ComparisonOperator.GREATER_THAN,
    ComparisonOperator.LESS_THAN,
    ComparisonOperator.GREATER_THAN_OR_EQUAL,
    ComparisonOperator.LESS_THAN_OR_EQUAL,
)


class StrategyValidationService:
    """Validasi lengkap StrategyDefinition sebelum disimpan/di-backtest."""

    @staticmethod
    def validate(definition: StrategyDefinition) -> None:
        StrategyValidationService._validate_name(definition.name)
        StrategyValidationService._validate_description(definition.description)
        StrategyValidationService._validate_group(definition.entry_rule, depth=1, rule_name="entry_rule")
        StrategyValidationService._validate_group(definition.exit_rule, depth=1, rule_name="exit_rule")
        StrategyValidationService._validate_position_sizing(definition.position_sizing)
        StrategyValidationService._validate_single_ml_model_name(definition)

    @staticmethod
    def _validate_name(name: str) -> None:
        if not name or not name.strip():
            raise StrategyValidationError("Nama strategi tidak boleh kosong")
        if len(name) > MAX_NAME_LENGTH:
            raise StrategyValidationError(
                f"Nama strategi maksimal {MAX_NAME_LENGTH} karakter"
            )

    @staticmethod
    def _validate_description(description: str) -> None:
        if len(description) > MAX_DESCRIPTION_LENGTH:
            raise StrategyValidationError(
                f"Deskripsi strategi maksimal {MAX_DESCRIPTION_LENGTH} karakter"
            )

    @staticmethod
    def _validate_group(group: ConditionGroup, depth: int, rule_name: str) -> None:
        if depth > MAX_NESTING_DEPTH:
            raise StrategyValidationError(
                f"{rule_name}: kedalaman nested condition group melebihi batas maksimum "
                f"({MAX_NESTING_DEPTH})"
            )

        for condition in group.conditions:
            StrategyValidationService._validate_condition(condition, rule_name)

        for sub_group in group.groups:
            StrategyValidationService._validate_group(sub_group, depth + 1, rule_name)

        if not group.conditions and not group.groups:
            raise StrategyValidationError(f"{rule_name}: condition tidak boleh kosong")

    @staticmethod
    def _validate_condition(condition: Condition, rule_name: str) -> None:
        StrategyValidationService._validate_operand(condition.left, rule_name)
        StrategyValidationService._validate_operand(condition.right, rule_name)
        StrategyValidationService._validate_ml_operator_pairing(condition, rule_name)

    @staticmethod
    def _validate_operand(operand: Operand, rule_name: str) -> None:
        if operand.type == OperandType.INDICATOR:
            if operand.indicator is None or not isinstance(operand.indicator, IndicatorType):
                raise StrategyValidationError(f"{rule_name}: indicator tidak dikenali")
            if operand.period is None or not (
                MIN_INDICATOR_PERIOD <= operand.period <= MAX_INDICATOR_PERIOD
            ):
                raise StrategyValidationError(
                    f"{rule_name}: period {operand.indicator.value} harus antara "
                    f"{MIN_INDICATOR_PERIOD} dan {MAX_INDICATOR_PERIOD}"
                )
        elif operand.type == OperandType.PRICE_FIELD:
            if operand.price_field is None or not isinstance(operand.price_field, PriceField):
                raise StrategyValidationError(f"{rule_name}: price field tidak dikenali")
        elif operand.type == OperandType.CONSTANT:
            StrategyValidationService._validate_constant_value(operand.constant_value, rule_name)
        elif operand.type == OperandType.ML_SIGNAL_LITERAL:
            if operand.ml_signal_literal is None or not isinstance(
                operand.ml_signal_literal, MLSignalType
            ):
                raise StrategyValidationError(f"{rule_name}: ML signal literal tidak dikenali")
        elif operand.type in (OperandType.ML_SIGNAL, OperandType.ML_PROBABILITY):
            StrategyValidationService._validate_model_name(operand.model_name, rule_name)
        else:
            raise StrategyValidationError(f"{rule_name}: operand type tidak dikenali")

    @staticmethod
    def _validate_constant_value(value: float | None, rule_name: str) -> None:
        if value is None:
            raise StrategyValidationError(f"{rule_name}: constant value wajib diisi")
        if value != value:  # NaN != NaN -- cara paling portable tanpa import math untuk 1 check
            raise StrategyValidationError(f"{rule_name}: constant value tidak boleh NaN")
        if value in (float("inf"), float("-inf")):
            raise StrategyValidationError(f"{rule_name}: constant value tidak boleh Infinity")

    @staticmethod
    def _validate_model_name(model_name: str | None, rule_name: str) -> None:
        """
        model_name OPSIONAL (None -> pakai default ML Signal Engine, lihat
        StrategyDefinition.ml_model_name()) -- kalau diisi, HARUS bounded
        dan hanya berisi karakter whitelist (alfanumerik/underscore/dash),
        TIDAK PERNAH ekspresi/kode/karakter spesial (mencegah
        "model-name injection" sekalipun tidak pernah dieksekusi).
        """
        if model_name is None:
            return
        if not model_name or len(model_name) > MAX_MODEL_NAME_LENGTH:
            raise StrategyValidationError(
                f"{rule_name}: model_name harus 1-{MAX_MODEL_NAME_LENGTH} karakter"
            )
        if not set(model_name) <= _MODEL_NAME_ALLOWED_CHARS:
            raise StrategyValidationError(
                f"{rule_name}: model_name hanya boleh huruf/angka/underscore/dash"
            )

    @staticmethod
    def _validate_ml_operator_pairing(condition: Condition, rule_name: str) -> None:
        """
        ML_SIGNAL hanya masuk akal dibandingkan dengan EQUAL/NOT_EQUAL
        (bukan GREATER_THAN dst -- signal bukan angka terurut).
        ML_PROBABILITY hanya masuk akal dengan operator perbandingan
        angka standar (bukan CROSSES_ABOVE/BELOW -- itu untuk deret
        per-bar, sedangkan ML_PROBABILITY adalah satu snapshot konstan,
        lihat MLStrategyContext).
        """
        operand_types = {condition.left.type, condition.right.type}

        if OperandType.ML_SIGNAL in operand_types or OperandType.ML_SIGNAL_LITERAL in operand_types:
            if condition.operator not in _ML_SIGNAL_ALLOWED_OPERATORS:
                raise StrategyValidationError(
                    f"{rule_name}: ML_SIGNAL hanya mendukung operator EQUAL/NOT_EQUAL"
                )
            if OperandType.ML_SIGNAL not in operand_types:
                raise StrategyValidationError(
                    f"{rule_name}: ML_SIGNAL_LITERAL harus dipasangkan dengan operand ML_SIGNAL"
                )

        if OperandType.ML_PROBABILITY in operand_types:
            if condition.operator not in _ML_PROBABILITY_ALLOWED_OPERATORS:
                raise StrategyValidationError(
                    f"{rule_name}: ML_PROBABILITY hanya mendukung operator perbandingan "
                    "(>, <, >=, <=), bukan crosses above/below"
                )
            other = condition.right if condition.left.type == OperandType.ML_PROBABILITY else condition.left
            if other.type != OperandType.CONSTANT:
                raise StrategyValidationError(
                    f"{rule_name}: ML_PROBABILITY harus dibandingkan dengan CONSTANT"
                )
            if not (0.0 <= other.constant_value <= 1.0):
                raise StrategyValidationError(
                    f"{rule_name}: nilai pembanding ML_PROBABILITY harus di rentang 0.0-1.0"
                )

    @staticmethod
    def _validate_single_ml_model_name(definition: StrategyDefinition) -> None:
        """
        Satu StrategyDefinition hanya boleh mereferensikan SATU
        model_name eksplisit -- backtest cuma me-resolve SATU
        MLStrategyContext (lihat BacktestStrategyFromHistoricalDataUseCase),
        jadi mencampur dua model_name berbeda dalam satu strategi adalah
        konfigurasi ambigu yang ditolak lebih awal, bukan dipilih salah
        satu secara diam-diam.
        """
        names = StrategyDefinition._model_names_in_group(
            definition.entry_rule
        ) | StrategyDefinition._model_names_in_group(definition.exit_rule)
        explicit_names = {n for n in names if n is not None}
        if len(explicit_names) > 1:
            raise StrategyValidationError(
                f"Strategy mereferensikan lebih dari satu model_name ML yang berbeda: "
                f"{sorted(explicit_names)} -- hanya satu model per strategi yang didukung"
            )

    @staticmethod
    def _validate_position_sizing(position_sizing: PositionSizing) -> None:
        if position_sizing.value <= 0:
            raise StrategyValidationError("Position sizing value harus lebih besar dari 0")
        if (
            position_sizing.type == PositionSizingType.PERCENT_OF_CAPITAL
            and position_sizing.value > MAX_PERCENT_OF_CAPITAL
        ):
            raise StrategyValidationError(
                f"Position sizing percent of capital maksimal {MAX_PERCENT_OF_CAPITAL}%"
            )
