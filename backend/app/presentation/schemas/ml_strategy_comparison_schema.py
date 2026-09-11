"""
Presentation Schemas: ML Strategy Comparison Request & Response
"""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field

from app.domain.services.ml.return_prediction_service import MIN_OBSERVATIONS
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.presentation.schemas.backtest_schema import TradeResponseSchema, TradeStatsResponseSchema

_MAX_OBSERVATIONS = 5000
_FiniteValue = Annotated[float, Field(allow_inf_nan=False)]


class CompareMlStrategyToBaselineRequestSchema(BaseModel):
    """
    Request body untuk POST /ml/return-prediction/compare -- field
    SAMA PERSIS dengan POST /ml/return-prediction/walk-forward (TIDAK
    ADA field baru yang menduplikasi input walk-forward yang sudah
    ada), supaya sisi ML dari perbandingan ini SELALU identik dengan
    hasil endpoint walk-forward untuk konfigurasi yang sama.
    """

    features: list[list[_FiniteValue]] = Field(
        ...,
        min_length=MIN_OBSERVATIONS + 1,
        max_length=_MAX_OBSERVATIONS,
        description="Matriks fitur: baris=titik waktu kronologis, kolom=fitur. Harus berjumlah baris yang sama dengan prices.",
    )
    prices: list[_FiniteValue] = Field(
        ...,
        min_length=MIN_OBSERVATIONS + 1,
        max_length=_MAX_OBSERVATIONS,
        description="Array harga historis, satu per baris features -- SAMA dipakai untuk ML & baseline.",
    )
    training_window: int = Field(252, gt=0, le=2000)
    prediction_horizon: int = Field(1, gt=0, le=252)
    retrain_every: int = Field(20, gt=0, le=1000)
    min_training_observations: int = Field(MIN_OBSERVATIONS, ge=MIN_OBSERVATIONS, le=2000)
    window_mode: str = Field("rolling", pattern="^(rolling|expanding)$")
    threshold: float = Field(0.0)
    initial_capital: float = Field(10_000.0, gt=0)
    transaction_cost_pct: float = Field(
        0.0, ge=0, lt=1, description="SAMA dipakai untuk ML & baseline (perbandingan adil)."
    )
    slippage_pct: float = Field(
        0.0, ge=0, lt=1, description="SAMA dipakai untuk ML & baseline (perbandingan adil)."
    )
    feature_names: list[str] | None = None
    include_trades: bool = Field(
        False, description="Kalau True, response juga menyertakan ml_trades/baseline_trades/*_trade_stats."
    )


class CompareMlStrategyToBaselineResponseSchema(BaseModel):
    """Response POST /ml/return-prediction/compare."""

    ml_total_return: float
    baseline_total_return: float
    return_difference: float

    ml_annualized_return: float
    baseline_annualized_return: float

    ml_volatility: float
    baseline_volatility: float
    volatility_difference: float

    ml_sharpe_ratio: float
    baseline_sharpe_ratio: float
    sharpe_difference: float

    ml_max_drawdown: float
    baseline_max_drawdown: float
    drawdown_difference: float

    ml_num_trades: int
    baseline_num_trades: int

    ml_win_rate: float
    baseline_win_rate: float

    ml_outperformed: bool

    ml_mse: float | None
    ml_rmse: float | None
    ml_mae: float | None
    ml_r_squared: float | None

    ml_trades: list[TradeResponseSchema] | None = None
    ml_trade_stats: TradeStatsResponseSchema | None = None
    baseline_trades: list[TradeResponseSchema] | None = None
    baseline_trade_stats: TradeStatsResponseSchema | None = None


class CompareMlStrategyToBaselineHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /ml/return-prediction/compare/historical --
    SAMA PERSIS dengan CompareMlStrategyToBaselineRequestSchema, kecuali
    `features`/`prices` diganti `symbol`/`start_date`/`end_date` (fitur
    & harga diresolusi lewat ResolveHistoricalMlFeaturesUseCase, bukan
    disuplai caller). SATU konfigurasi ini dipakai KEDUA sisi (ML &
    Buy & Hold) -- TIDAK ADA field terpisah untuk baseline.
    """

    symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    training_window: int = Field(252, gt=0, le=2000)
    prediction_horizon: int = Field(1, gt=0, le=252)
    retrain_every: int = Field(20, gt=0, le=1000)
    min_training_observations: int = Field(MIN_OBSERVATIONS, ge=MIN_OBSERVATIONS, le=2000)
    window_mode: str = Field("rolling", pattern="^(rolling|expanding)$")
    threshold: float = Field(0.0)
    initial_capital: float = Field(10_000.0, gt=0)
    transaction_cost_pct: float = Field(0.0, ge=0, lt=1)
    slippage_pct: float = Field(0.0, ge=0, lt=1)
    include_trades: bool = False


class CompareMlStrategyToBaselineHistoricalResponseSchema(BaseModel):
    """Response POST /ml/return-prediction/compare/historical."""

    status: AnalysisAvailability
    result: CompareMlStrategyToBaselineResponseSchema | None
    reason: str | None
    observations_used: int
