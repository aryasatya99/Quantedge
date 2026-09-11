"""
Domain Entity: StrategyDefinition

Model deklaratif untuk strategi trading yang dibuat user lewat Visual
Strategy Builder. INI BUKAN kode yang dieksekusi -- hanya struktur data
(indicator + operator + nilai) yang divalidasi lalu diterjemahkan
menjadi objek `Strategy` (lihat app/domain/services/strategies/
base_strategy.py) oleh StrategyAdapter, supaya bisa dijalankan lewat
BacktestingService yang SUDAH ADA tanpa duplikasi engine sama sekali.

Tidak ada `eval`/`exec`/kode Python arbitrer di mana pun dalam struktur
ini -- hanya enum dan angka. Lihat StrategyValidationService untuk
validasi lengkap sebelum sebuah StrategyDefinition dianggap valid.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from app.domain.entities.ml_signal import MLSignalType


class IndicatorType(str, Enum):
    """
    Indikator teknikal yang didukung. HANYA SMA/EMA/RSI untuk saat ini --
    MACD dan Bollinger Bands SENGAJA belum diimplementasikan (lihat
    TechnicalIndicatorsService) karena membutuhkan desain output
    multi-series (mis. MACD line + signal line) yang belum diintegrasikan
    ke ConditionEvaluator. Menambahkannya di sini tanpa implementasi
    nyata akan jadi data palsu -- dilarang oleh brief task.
    """

    SMA = "SMA"
    EMA = "EMA"
    RSI = "RSI"


class PriceField(str, Enum):
    """
    Field harga yang bisa dipakai sebagai operand. HANYA CLOSE yang
    didukung -- aplikasi ini tidak menyimpan data historis OHLC (Open/
    High/Low), hanya satu deret harga (`close`) yang dipakai
    BacktestingService yang sudah ada. OPEN/HIGH/LOW sengaja tidak
    didukung, bukan diabaikan diam-diam.
    """

    CLOSE = "CLOSE"


class OperandType(str, Enum):
    """
    Jenis operand dalam sebuah Condition.

    ML_SIGNAL/ML_PROBABILITY MENGACU pada hasil ML Signal Engine yang
    SUDAH ADA (lihat GenerateMLSignalUseCase) -- operand ini TIDAK
    PERNAH melatih model baru atau menghitung probabilitas sendiri,
    hanya membawa REFERENSI (model_name, opsional) yang di-resolve
    lewat MLStrategyContext saat evaluasi/backtest. ML_SIGNAL_LITERAL
    adalah nilai BUY/HOLD/SELL konstan (operand pembanding, mis. sisi
    kanan "ML_SIGNAL == BUY") -- BUKAN referensi ke model, hanya enum
    literal seperti CONSTANT untuk angka.
    """

    INDICATOR = "INDICATOR"
    PRICE_FIELD = "PRICE_FIELD"
    CONSTANT = "CONSTANT"
    ML_SIGNAL = "ML_SIGNAL"
    ML_PROBABILITY = "ML_PROBABILITY"
    ML_SIGNAL_LITERAL = "ML_SIGNAL_LITERAL"


class ComparisonOperator(str, Enum):
    """Operator perbandingan antar dua operand."""

    GREATER_THAN = "GREATER_THAN"
    LESS_THAN = "LESS_THAN"
    GREATER_THAN_OR_EQUAL = "GREATER_THAN_OR_EQUAL"
    LESS_THAN_OR_EQUAL = "LESS_THAN_OR_EQUAL"
    EQUAL = "EQUAL"
    NOT_EQUAL = "NOT_EQUAL"
    CROSSES_ABOVE = "CROSSES_ABOVE"
    CROSSES_BELOW = "CROSSES_BELOW"


class LogicalOperator(str, Enum):
    """Operator logika untuk menggabungkan beberapa condition/group."""

    AND = "AND"
    OR = "OR"


class PositionSizingType(str, Enum):
    """
    Jenis position sizing yang didukung.

    PERCENT_OF_CAPITAL: DIKONSUMSI oleh DynamicStrategy (lihat
    app/domain/services/strategies/dynamic_strategy.py) -- `value/100`
    dipakai sebagai exposure fraction (0 < fraction <= 1) yang
    dikalikan ke posisi saat sinyal aktif, TANPA mengubah
    BacktestingService sama sekali (engine sudah generic terhadap
    besaran posisi, bukan cuma 0/1). `value=100` = exposure penuh =
    perilaku backtest SEBELUM position sizing diaktifkan (byte-identical).

    FIXED_QUANTITY: MASIH TIDAK dikonsumsi backtest -- engine ini
    return-based (fraction-of-capital), bukan share/harga, sehingga
    exposure fraction dari kuantitas saham tetap akan drift setiap
    periode seiring equity ber-compound; mendukungnya butuh engine
    fill-price/share-level yang di luar scope. Strategy dengan
    FIXED_QUANTITY backtest di exposure penuh (1.0) -- SAMA PERSIS
    dengan perilaku sebelum position sizing diaktifkan -- keterbatasan
    yang didokumentasikan eksplisit, BUKAN bug/fabrikasi diam-diam.
    """

    PERCENT_OF_CAPITAL = "PERCENT_OF_CAPITAL"
    FIXED_QUANTITY = "FIXED_QUANTITY"


@dataclass(frozen=True)
class Operand:
    """
    Satu sisi (kiri/kanan) dari sebuah Condition.

    `model_name` HANYA dipakai untuk ML_SIGNAL/ML_PROBABILITY -- string
    identifier yang divalidasi bounded (lihat StrategyValidationService,
    MAX_MODEL_NAME_LENGTH & charset whitelist), BUKAN ekspresi/kode.
    `ml_signal_literal` HANYA dipakai untuk ML_SIGNAL_LITERAL -- enum
    MLSignalType, bukan string bebas.
    """

    type: OperandType
    indicator: IndicatorType | None = None
    period: int | None = None
    price_field: PriceField | None = None
    constant_value: float | None = None
    ml_signal_literal: MLSignalType | None = None
    model_name: str | None = None


@dataclass(frozen=True)
class Condition:
    """Satu perbandingan atomik: left <operator> right."""

    left: Operand
    operator: ComparisonOperator
    right: Operand


@dataclass(frozen=True)
class ConditionGroup:
    """
    Kumpulan condition (dan opsional sub-group bersarang) yang
    digabungkan dengan satu operator logika (AND/OR).

    Struktur ini rekursif (mendukung nested group) sesuai arsitektur
    yang diminta brief task, tapi StrategyValidationService membatasi
    kedalaman nesting (lihat MAX_NESTING_DEPTH) supaya tetap praktis
    dievaluasi dan tidak jadi vector serah-terima payload raksasa.
    """

    operator: LogicalOperator
    conditions: list[Condition] = field(default_factory=list)
    groups: list["ConditionGroup"] = field(default_factory=list)


@dataclass(frozen=True)
class PositionSizing:
    """Konfigurasi ukuran posisi -- lihat catatan di PositionSizingType."""

    type: PositionSizingType
    value: float


@dataclass
class StrategyDefinition:
    """Definisi strategi lengkap milik satu user."""

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    description: str
    symbol: str | None
    timeframe: str | None
    entry_rule: ConditionGroup
    exit_rule: ConditionGroup
    position_sizing: PositionSizing
    created_at: datetime
    updated_at: datetime

    @staticmethod
    def create_new(
        user_id: uuid.UUID,
        name: str,
        description: str,
        symbol: str | None,
        timeframe: str | None,
        entry_rule: ConditionGroup,
        exit_rule: ConditionGroup,
        position_sizing: PositionSizing,
    ) -> "StrategyDefinition":
        """Factory method untuk membuat StrategyDefinition baru."""
        now = datetime.now()
        return StrategyDefinition(
            id=uuid.uuid4(),
            user_id=user_id,
            name=name,
            description=description,
            symbol=symbol,
            timeframe=timeframe,
            entry_rule=entry_rule,
            exit_rule=exit_rule,
            position_sizing=position_sizing,
            created_at=now,
            updated_at=now,
        )

    def update_definition(
        self,
        name: str,
        description: str,
        symbol: str | None,
        timeframe: str | None,
        entry_rule: ConditionGroup,
        exit_rule: ConditionGroup,
        position_sizing: PositionSizing,
    ) -> None:
        """Memperbarui definisi strategi yang sudah ada."""
        self.name = name
        self.description = description
        self.symbol = symbol
        self.timeframe = timeframe
        self.entry_rule = entry_rule
        self.exit_rule = exit_rule
        self.position_sizing = position_sizing
        self.updated_at = datetime.now()

    def count_conditions(self) -> int:
        """Menghitung total condition (rekursif) di entry + exit rule -- untuk ringkasan UI."""
        return self._count_group(self.entry_rule) + self._count_group(self.exit_rule)

    @staticmethod
    def _count_group(group: ConditionGroup) -> int:
        return len(group.conditions) + sum(
            StrategyDefinition._count_group(sub) for sub in group.groups
        )

    def max_indicator_period(self) -> int:
        """
        Period indicator terbesar yang dipakai di entry_rule + exit_rule
        (rekursif, termasuk nested group) -- dipakai untuk menentukan
        berapa banyak observasi harga historis yang dibutuhkan supaya
        strategi ini bisa menghasilkan sinyal yang valid (mis. strategi
        yang memakai SMA(50) butuh minimal 50 titik harga sebelum
        SMA-nya berhenti NaN). Mengembalikan 0 kalau tidak ada operand
        indicator sama sekali (mis. hanya membandingkan harga vs konstanta).
        """
        return max(
            self._max_period_in_group(self.entry_rule),
            self._max_period_in_group(self.exit_rule),
        )

    @staticmethod
    def _max_period_in_group(group: ConditionGroup) -> int:
        periods = [0]
        for condition in group.conditions:
            for operand in (condition.left, condition.right):
                if operand.type == OperandType.INDICATOR and operand.period is not None:
                    periods.append(operand.period)
        for sub_group in group.groups:
            periods.append(StrategyDefinition._max_period_in_group(sub_group))
        return max(periods)

    def uses_ml_operands(self) -> bool:
        """
        True jika entry_rule/exit_rule (rekursif) memakai ML_SIGNAL atau
        ML_PROBABILITY -- dipakai caller (mis.
        BacktestStrategyFromHistoricalDataUseCase) untuk memutuskan
        apakah perlu me-resolve MLStrategyContext lewat ML Signal
        Engine yang SUDAH ADA sebelum menjalankan backtest.
        """
        return self._group_uses_ml_operands(self.entry_rule) or self._group_uses_ml_operands(
            self.exit_rule
        )

    @staticmethod
    def _group_uses_ml_operands(group: ConditionGroup) -> bool:
        for condition in group.conditions:
            for operand in (condition.left, condition.right):
                if operand.type in (OperandType.ML_SIGNAL, OperandType.ML_PROBABILITY):
                    return True
        return any(
            StrategyDefinition._group_uses_ml_operands(sub_group) for sub_group in group.groups
        )

    def ml_model_name(self) -> str | None:
        """
        Mengembalikan model_name yang dipakai operand ML_SIGNAL/
        ML_PROBABILITY di strategi ini (None kalau tidak ada operand ML
        sama sekali, ATAU kalau tidak ada satupun operand ML yang
        secara eksplisit menyebut model_name -- caller lalu memakai
        default model ML Signal Engine). VALIDASI bahwa semua operand
        ML dalam satu strategi memakai model_name yang SAMA dilakukan
        di StrategyValidationService, BUKAN di sini -- method ini murni
        pembacaan data, tidak melempar exception.
        """
        names = self._model_names_in_group(self.entry_rule) | self._model_names_in_group(
            self.exit_rule
        )
        explicit_names = {n for n in names if n is not None}
        return next(iter(explicit_names), None)

    @staticmethod
    def _model_names_in_group(group: ConditionGroup) -> set[str | None]:
        names: set[str | None] = set()
        for condition in group.conditions:
            for operand in (condition.left, condition.right):
                if operand.type in (OperandType.ML_SIGNAL, OperandType.ML_PROBABILITY):
                    names.add(operand.model_name)
        for sub_group in group.groups:
            names |= StrategyDefinition._model_names_in_group(sub_group)
        return names
