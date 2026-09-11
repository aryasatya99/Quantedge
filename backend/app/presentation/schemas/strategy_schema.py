"""
Presentation Schemas: Strategy Builder Request & Response

Whitelist ketat via Pydantic Literal/Enum -- payload yang tidak sesuai
whitelist (indicator/operator tidak dikenal, dst) langsung ditolak
FastAPI dengan 422 sebelum sempat menyentuh domain layer sama sekali.
Ini lapisan pertahanan pertama terhadap "arbitrary code" -- schema ini
hanya menerima data terstruktur (enum + angka), tidak pernah string
kode/ekspresi bebas.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field

from app.domain.entities.ml_signal import MLSignalType
from app.domain.entities.strategy_definition import (
    ComparisonOperator,
    IndicatorType,
    LogicalOperator,
    OperandType,
    PositionSizingType,
    PriceField,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.presentation.schemas.backtest_schema import RunBacktestResponseSchema

# `allow_inf_nan=False` menolak NaN/Infinity LANGSUNG di lapisan schema
# (defense-in-depth di atas StrategyValidationService.
# _validate_constant_value yang sudah ada) -- lihat pola yang sama di
# ml_signal_schema.py.
_FiniteConstant = Annotated[float, Field(allow_inf_nan=False)]

# Sama dengan batas yang sudah dipakai POST /backtest/run & POST /ml/train
# -- mencegah payload prices tak terbatas memicu komputasi pandas yang
# sangat mahal dalam satu request.
_MAX_PRICE_POINTS = 5000


class OperandSchema(BaseModel):
    """
    Satu sisi (kiri/kanan) dari sebuah condition. `model_name`
    (ML_SIGNAL/ML_PROBABILITY) & `ml_signal_literal` (ML_SIGNAL_LITERAL)
    divalidasi ulang lebih ketat oleh StrategyValidationService --
    batasan di sini hanya lapisan pertama (tipe & panjang).
    """

    type: OperandType
    indicator: IndicatorType | None = None
    period: int | None = Field(None, description="Wajib diisi jika type=INDICATOR")
    price_field: PriceField | None = Field(None, description="Wajib diisi jika type=PRICE_FIELD")
    constant_value: _FiniteConstant | None = Field(
        None, description="Wajib diisi jika type=CONSTANT"
    )
    ml_signal_literal: MLSignalType | None = Field(
        None, description="Wajib diisi jika type=ML_SIGNAL_LITERAL"
    )
    model_name: str | None = Field(
        None,
        max_length=64,
        description="Opsional untuk type=ML_SIGNAL/ML_PROBABILITY -- default model ML Signal Engine jika kosong",
    )


class ConditionSchema(BaseModel):
    """Satu perbandingan atomik: left <operator> right."""

    left: OperandSchema
    operator: ComparisonOperator
    right: OperandSchema


class ConditionGroupSchema(BaseModel):
    """Kumpulan condition (+ opsional sub-group bersarang) digabung AND/OR."""

    operator: LogicalOperator
    conditions: list[ConditionSchema] = Field(default_factory=list)
    groups: list["ConditionGroupSchema"] = Field(default_factory=list)


ConditionGroupSchema.model_rebuild()


class PositionSizingSchema(BaseModel):
    """Konfigurasi ukuran posisi."""

    type: PositionSizingType
    value: float = Field(..., gt=0)


class CreateStrategyRequestSchema(BaseModel):
    """Request body untuk POST /strategies."""

    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field("", max_length=1000)
    symbol: str | None = Field(None, max_length=20)
    timeframe: str | None = Field(None, max_length=20)
    entry_rule: ConditionGroupSchema
    exit_rule: ConditionGroupSchema
    position_sizing: PositionSizingSchema


class UpdateStrategyRequestSchema(CreateStrategyRequestSchema):
    """Request body untuk PUT /strategies/{id} -- struktur sama dengan create."""


class StrategyResponseSchema(BaseModel):
    """Response merepresentasikan satu strategy."""

    id: str
    name: str
    description: str
    symbol: str | None
    timeframe: str | None
    entry_rule: ConditionGroupSchema
    exit_rule: ConditionGroupSchema
    position_sizing: PositionSizingSchema
    condition_count: int
    created_at: str
    updated_at: str


class MessageResponseSchema(BaseModel):
    """Response sederhana berisi pesan (dipakai untuk delete)."""

    message: str


class BacktestStrategyRequestSchema(BaseModel):
    """Request body untuk POST /strategies/{id}/backtest."""

    prices: list[float] = Field(
        ...,
        min_length=60,
        max_length=_MAX_PRICE_POINTS,
        description="Array harga historis (minimal 60 titik data)",
    )
    initial_capital: float = Field(10_000.0, gt=0)
    transaction_cost_pct: float = Field(
        0.0, ge=0, lt=1, description="Biaya transaksi per trade, misal 0.001 = 0.1%"
    )
    benchmark_prices: list[_FiniteConstant] | None = Field(
        None,
        min_length=60,
        max_length=_MAX_PRICE_POINTS,
        description=(
            "Opsional -- array harga benchmark untuk dibandingkan (mis. SPY), HARUS "
            "berjumlah titik yang sama dengan `prices` (korespondensi index langsung, "
            "tidak ada tanggal di endpoint ini -- sama persis dengan POST /backtest/run). "
            "None berarti tidak ada perbandingan benchmark -- hasil backtest lain sama "
            "sekali tidak berubah."
        ),
    )
    risk_free_rate: float = Field(
        0.02,
        description=(
            "Risk-free rate untuk kalkulasi alpha benchmark (lewat CAPMService), TERPISAH "
            "dari asumsi Sharpe ratio backtest (tetap rf=0, tidak diubah field ini)."
        ),
    )
    slippage_pct: float = Field(
        0.0,
        ge=0,
        lt=1,
        description=(
            "Degradasi return per posisi berubah, misal 0.0005 = 0.05% -- TERPISAH dari "
            "transaction_cost_pct, sama persis dengan POST /backtest/run. Default 0.0 -- "
            "hasil backtest existing tidak berubah."
        ),
    )
    spread_cost_pct: float = Field(
        0.0, ge=0, lt=1, allow_inf_nan=False, description="Milestone 19 -- sama persis dengan POST /backtest/run."
    )
    fixed_fee: float = Field(
        0.0, ge=0, allow_inf_nan=False, description="Milestone 19 -- sama persis dengan POST /backtest/run."
    )
    include_trades: bool = Field(
        False,
        description=(
            "Opsional -- sama persis dengan include_trades di POST /backtest/run. Default "
            "False -- response shape sama persis dengan sebelum fitur ini ada."
        ),
    )


class BacktestStrategyHistoricalRequestSchema(BaseModel):
    """Request body untuk POST /strategies/{id}/backtest/historical."""

    symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    initial_capital: float = Field(10_000.0, gt=0)
    transaction_cost_pct: float = Field(
        0.0, ge=0, lt=1, description="Biaya transaksi per trade, misal 0.001 = 0.1%"
    )
    benchmark_symbol: str | None = Field(
        None,
        max_length=20,
        description=(
            "Opsional -- symbol benchmark (mis. SPY) untuk dibandingkan, diresolusi lewat "
            "Historical Market Data infra yang sama. None berarti tidak ada perbandingan "
            "benchmark. Kalau resolusi gagal/observasi tidak cukup, backtest utama TETAP "
            "AVAILABLE -- hanya benchmark_return/alpha/beta yang None."
        ),
    )
    risk_free_rate: float = Field(
        0.02,
        description="Risk-free rate untuk kalkulasi alpha benchmark, TERPISAH dari asumsi Sharpe (rf=0).",
    )
    slippage_pct: float = Field(
        0.0,
        ge=0,
        lt=1,
        description=(
            "Degradasi return per posisi berubah, misal 0.0005 = 0.05% -- TERPISAH dari "
            "transaction_cost_pct, sama persis dengan POST /backtest/run. Default 0.0 -- "
            "hasil backtest existing tidak berubah."
        ),
    )
    spread_cost_pct: float = Field(
        0.0, ge=0, lt=1, allow_inf_nan=False, description="Milestone 19 -- sama persis dengan POST /backtest/run."
    )
    fixed_fee: float = Field(
        0.0, ge=0, allow_inf_nan=False, description="Milestone 19 -- sama persis dengan POST /backtest/run."
    )
    include_trades: bool = Field(
        False,
        description=(
            "Opsional -- sama persis dengan include_trades di POST /backtest/run. "
            "entry_date/exit_date trade diisi dari data historis yang SUDAH diambil "
            "(tidak ada request kedua). Default False -- response shape sama persis "
            "dengan sebelum fitur ini ada."
        ),
    )


class BacktestStrategyHistoricalResponseSchema(BaseModel):
    """Response POST /strategies/{id}/backtest/historical."""

    status: AnalysisAvailability
    result: RunBacktestResponseSchema | None
    reason: str | None
    observations_used: int
