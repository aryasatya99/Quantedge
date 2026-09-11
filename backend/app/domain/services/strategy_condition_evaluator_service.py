"""
Domain Service: StrategyConditionEvaluatorService

Mengevaluasi Condition/ConditionGroup dari StrategyDefinition menjadi
deret boolean (pd.Series[bool]) terhadap satu deret harga historis --
INI YANG MENGGANTIKAN "eval() kode arbitrer". Hanya operand & operator
yang berasal dari whitelist enum (IndicatorType, ComparisonOperator,
dst) yang bisa dievaluasi; tidak ada jalur untuk menjalankan ekspresi
Python sembarangan.

Vectorized penuh (pandas), konsisten dengan gaya BacktestingService dan
MovingAverageCrossoverStrategy yang sudah ada -- tidak ada loop manual
per-titik data untuk evaluasi condition individual.

INTEGRASI ML SIGNAL ENGINE (ML_SIGNAL/ML_PROBABILITY):
`ml_context` (opsional, default None -- PENUH backward compatible
dengan seluruh strategi non-ML yang sudah ada) adalah SATU snapshot
MLStrategyContext yang di-resolve DI LUAR service ini (lihat
GenerateMLSignalUseCase -- ML Signal Engine yang sudah ada TETAP
satu-satunya sumber prediksi, TIDAK ADA inferensi ML di sini sama
sekali). Operand ML_SIGNAL/ML_PROBABILITY resolve menjadi nilai
KONSTAN (broadcast ke seluruh Series lewat perbandingan pandas
standar), bukan deret per-bar -- lihat docstring MLStrategyContext
untuk keterbatasan yang disengaja ini.
"""

import math

import pandas as pd

from app.domain.entities.ml_strategy_context import MLStrategyContext
from app.domain.entities.strategy_definition import (
    ComparisonOperator,
    Condition,
    ConditionGroup,
    LogicalOperator,
    Operand,
    OperandType,
)
from app.domain.exceptions.domain_exceptions import MLContextRequiredError
from app.domain.services.indicators.technical_indicators_service import (
    TechnicalIndicatorsService,
)

_ML_OPERAND_TYPES = (OperandType.ML_SIGNAL, OperandType.ML_PROBABILITY)


class StrategyConditionEvaluatorService:
    """Mengevaluasi ConditionGroup menjadi pd.Series[bool] terhadap deret harga."""

    @staticmethod
    def evaluate_group(
        group: ConditionGroup,
        prices: pd.Series,
        ml_context: MLStrategyContext | None = None,
    ) -> pd.Series:
        """Evaluasi rekursif: gabungkan seluruh condition & sub-group dengan AND/OR."""
        results: list[pd.Series] = [
            StrategyConditionEvaluatorService._evaluate_condition(c, prices, ml_context)
            for c in group.conditions
        ] + [
            StrategyConditionEvaluatorService.evaluate_group(sub, prices, ml_context)
            for sub in group.groups
        ]

        if not results:
            return pd.Series(False, index=prices.index)

        combined = results[0]
        for series in results[1:]:
            combined = (combined & series) if group.operator == LogicalOperator.AND else (
                combined | series
            )
        return combined

    @staticmethod
    def _evaluate_condition(
        condition: Condition, prices: pd.Series, ml_context: MLStrategyContext | None
    ) -> pd.Series:
        left = StrategyConditionEvaluatorService._resolve_operand(condition.left, prices, ml_context)
        right = StrategyConditionEvaluatorService._resolve_operand(
            condition.right, prices, ml_context
        )

        operator = condition.operator
        if operator == ComparisonOperator.GREATER_THAN:
            result = left > right
        elif operator == ComparisonOperator.LESS_THAN:
            result = left < right
        elif operator == ComparisonOperator.GREATER_THAN_OR_EQUAL:
            result = left >= right
        elif operator == ComparisonOperator.LESS_THAN_OR_EQUAL:
            result = left <= right
        elif operator == ComparisonOperator.EQUAL:
            result = left == right
        elif operator == ComparisonOperator.NOT_EQUAL:
            result = left != right
        elif operator == ComparisonOperator.CROSSES_ABOVE:
            left_prev = left.shift(1) if isinstance(left, pd.Series) else left
            right_prev = right.shift(1) if isinstance(right, pd.Series) else right
            result = (left_prev <= right_prev) & (left > right)
        elif operator == ComparisonOperator.CROSSES_BELOW:
            left_prev = left.shift(1) if isinstance(left, pd.Series) else left
            right_prev = right.shift(1) if isinstance(right, pd.Series) else right
            result = (left_prev >= right_prev) & (left < right)
        else:
            raise ValueError(f"Operator tidak didukung: {operator}")

        # Kedua operand bisa jadi SAMA-SAMA scalar (mis. ML_SIGNAL vs
        # ML_SIGNAL_LITERAL, atau ML_PROBABILITY vs CONSTANT) --
        # perbandingan scalar<->scalar menghasilkan bool Python polos,
        # BUKAN pd.Series. Broadcast eksplisit ke Series sepanjang
        # `prices` supaya kontrak return type (selalu pd.Series[bool])
        # konsisten untuk SEMUA condition, termasuk yang murni ML.
        if not isinstance(result, pd.Series):
            result = pd.Series(bool(result), index=prices.index)
        return result

    @staticmethod
    def _resolve_operand(
        operand: Operand, prices: pd.Series, ml_context: MLStrategyContext | None
    ) -> pd.Series | float | str:
        if operand.type == OperandType.CONSTANT:
            value = float(operand.constant_value)
            if math.isnan(value) or math.isinf(value):
                raise ValueError(f"constant_value tidak boleh NaN/Infinity: {value}")
            return value
        if operand.type == OperandType.PRICE_FIELD:
            # Hanya CLOSE yang didukung -- lihat PriceField di strategy_definition.py.
            return prices
        if operand.type == OperandType.INDICATOR:
            if operand.indicator.value == "SMA":
                return TechnicalIndicatorsService.sma(prices, operand.period)
            if operand.indicator.value == "EMA":
                return TechnicalIndicatorsService.ema(prices, operand.period)
            if operand.indicator.value == "RSI":
                return TechnicalIndicatorsService.rsi(prices, operand.period)
            raise ValueError(f"Indicator tidak didukung: {operand.indicator}")
        if operand.type == OperandType.ML_SIGNAL_LITERAL:
            return operand.ml_signal_literal.value
        if operand.type in _ML_OPERAND_TYPES:
            if ml_context is None:
                raise MLContextRequiredError(
                    f"Strategy memakai operand {operand.type.value} tapi tidak ada "
                    "MLStrategyContext yang diberikan -- lihat "
                    "BacktestStrategyFromHistoricalDataUseCase untuk cara me-resolve-nya "
                    "lewat ML Signal Engine yang sudah ada sebelum backtest dijalankan."
                )
            if operand.type == OperandType.ML_SIGNAL:
                return ml_context.signal.value
            return ml_context.probability_up  # ML_PROBABILITY

        raise ValueError(f"Operand type tidak didukung: {operand.type}")
