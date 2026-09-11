"""
Presentation Schemas: Research Analysis Request & Response
"""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field

from app.domain.services.ml.return_prediction_service import MIN_OBSERVATIONS
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.presentation.schemas.backtest_schema import RunBacktestResponseSchema
from app.presentation.schemas.ml_strategy_comparison_schema import (
    CompareMlStrategyToBaselineResponseSchema,
)
from app.presentation.schemas.portfolio_theory_schema import (
    AnalyzeCapmResponseSchema,
    RunFactorRegressionResponseSchema,
)
from app.presentation.schemas.risk_analytics_schema import CalculateVarResponseSchema

_MAX_OBSERVATIONS = 5000
_FiniteValue = Annotated[float, Field(allow_inf_nan=False)]


class GenerateResearchAnalysisRequestSchema(BaseModel):
    """
    Request body untuk POST /research/analyze -- backtest (WAJIB, field
    sama dengan POST /backtest/run) + risk (opsional toggle) + factor
    (opsional, hanya dihitung kalau factor_returns disuplai) + ML
    (opsional, hanya dihitung kalau ml_features disuplai).
    """

    prices: list[_FiniteValue] = Field(..., min_length=60, max_length=_MAX_OBSERVATIONS)
    short_window: int = Field(20, gt=0)
    long_window: int = Field(50, gt=0)
    initial_capital: float = Field(10_000.0, gt=0)
    transaction_cost_pct: float = Field(0.0, ge=0, lt=1)
    slippage_pct: float = Field(0.0, ge=0, lt=1)
    include_trades: bool = False

    include_risk: bool = Field(
        True,
        description="Kalau True, deret return strategi (dari equity_curve backtest) dianalisis lewat CalculateVarUseCase.",
    )
    var_confidence_level: float = Field(0.95, gt=0, lt=1)

    benchmark_returns: list[_FiniteValue] | None = Field(
        None,
        description="Opsional -- kalau disuplai, CAPM dijalankan terhadap return strategi (dari equity_curve backtest); HARUS berjumlah observasi yang sama.",
    )
    risk_free_rate: float = Field(0.02, description="Dipakai untuk benchmark CAPM (kalau benchmark_returns disuplai).")

    factor_returns: dict[str, list[_FiniteValue]] | None = Field(
        None,
        description="Opsional -- kalau disuplai, factor regression dijalankan terhadap return strategi (dari equity_curve backtest).",
    )

    ml_features: list[list[_FiniteValue]] | None = Field(
        None,
        min_length=MIN_OBSERVATIONS + 1,
        max_length=_MAX_OBSERVATIONS,
        description="Opsional -- kalau disuplai, ML walk-forward vs Buy & Hold comparison dijalankan (harus berjumlah baris yang sama dengan prices).",
    )
    ml_training_window: int = Field(252, gt=0, le=2000)
    ml_prediction_horizon: int = Field(1, gt=0, le=252)
    ml_retrain_every: int = Field(20, gt=0, le=1000)
    ml_min_training_observations: int = Field(MIN_OBSERVATIONS, ge=MIN_OBSERVATIONS, le=2000)
    ml_window_mode: str = Field("rolling", pattern="^(rolling|expanding)$")
    ml_threshold: float = Field(0.0)


class GenerateResearchAnalysisResponseSchema(BaseModel):
    """Response POST /research/analyze -- komposisi hasil use case yang sudah ada."""

    backtest: RunBacktestResponseSchema
    risk: CalculateVarResponseSchema | None
    benchmark: AnalyzeCapmResponseSchema | None = None
    factor: RunFactorRegressionResponseSchema | None
    ml_comparison: CompareMlStrategyToBaselineResponseSchema | None
    insights: list[str]


class GenerateResearchAnalysisHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /research/analyze/historical -- SAMA PERSIS
    dengan GenerateResearchAnalysisRequestSchema, kecuali `prices`
    diganti `symbol`/`start_date`/`end_date` (harga diresolusi lewat
    Historical Market Data infra yang sudah ada, bukan disuplai
    caller). Factor/ML TETAP opsional raw-array (lihat
    GenerateResearchAnalysisFromHistoricalDataUseCase) -- tidak
    diresolusi otomatis dari symbol.
    """

    symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    short_window: int = Field(20, gt=0)
    long_window: int = Field(50, gt=0)
    initial_capital: float = Field(10_000.0, gt=0)
    transaction_cost_pct: float = Field(0.0, ge=0, lt=1)
    slippage_pct: float = Field(0.0, ge=0, lt=1)
    include_trades: bool = False

    include_risk: bool = Field(
        True,
        description="Kalau True, deret return strategi (dari equity_curve backtest) dianalisis lewat CalculateVarUseCase.",
    )
    var_confidence_level: float = Field(0.95, gt=0, lt=1)

    benchmark_symbol: str | None = Field(
        None,
        max_length=20,
        description="Opsional -- kalau disuplai, benchmark CAPM dijalankan terhadap symbol ini (return diresolusi & diselaraskan by-date dengan strategy returns).",
    )
    risk_free_rate: float = Field(0.02, description="Dipakai untuk benchmark CAPM (kalau benchmark_symbol disuplai).")

    factor_returns: dict[str, list[_FiniteValue]] | None = Field(
        None,
        description="Opsional -- kalau disuplai, factor regression dijalankan terhadap return strategi (dari equity_curve backtest).",
    )

    ml_features: list[list[_FiniteValue]] | None = Field(
        None,
        description="Opsional -- kalau disuplai, ML walk-forward vs Buy & Hold comparison dijalankan (harus berjumlah baris yang sama dengan jumlah observasi historis yang diresolusi).",
    )
    ml_training_window: int = Field(252, gt=0, le=2000)
    ml_prediction_horizon: int = Field(1, gt=0, le=252)
    ml_retrain_every: int = Field(20, gt=0, le=1000)
    ml_min_training_observations: int = Field(MIN_OBSERVATIONS, ge=MIN_OBSERVATIONS, le=2000)
    ml_window_mode: str = Field("rolling", pattern="^(rolling|expanding)$")
    ml_threshold: float = Field(0.0)


class GenerateResearchAnalysisHistoricalResponseSchema(BaseModel):
    """
    Response POST /research/analyze/historical.

    `benchmark_reason` -- terisi HANYA kalau `benchmark_symbol` diminta
    tapi resolusi/alignment-nya gagal (request tetap AVAILABLE, section
    lain tetap valid; `result.benchmark` None) -- lihat
    GenerateResearchAnalysisFromHistoricalDataOutput.
    """

    status: AnalysisAvailability
    result: GenerateResearchAnalysisResponseSchema | None
    reason: str | None
    observations_used: int
    benchmark_reason: str | None = None
