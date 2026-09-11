"""
Presentation Schemas: ML Return Prediction Walk-Forward Request & Response
"""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field

from app.domain.services.ml.return_prediction_service import MIN_OBSERVATIONS
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.presentation.schemas.backtest_schema import TradeResponseSchema, TradeStatsResponseSchema

_MAX_OBSERVATIONS = 5000
_FiniteValue = Annotated[float, Field(allow_inf_nan=False)]


class RunReturnPredictionWalkForwardBacktestRequestSchema(BaseModel):
    """Request body untuk POST /ml/return-prediction/walk-forward."""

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
        description="Array harga historis, satu per baris features.",
    )
    # Batas atas mencegah konfigurasi yang memicu ratusan/ribuan siklus
    # re-training XGBoost dalam satu request (pola yang sama dengan
    # POST /ml/backtest/walk-forward yang sudah ada).
    training_window: int = Field(252, gt=0, le=2000)
    prediction_horizon: int = Field(1, gt=0, le=252)
    retrain_every: int = Field(20, gt=0, le=1000)
    min_training_observations: int = Field(MIN_OBSERVATIONS, ge=MIN_OBSERVATIONS, le=2000)
    window_mode: str = Field("rolling", pattern="^(rolling|expanding)$")
    threshold: float = Field(
        0.0,
        description="predicted_return > threshold -> long (posisi 1), selain itu -> flat (posisi 0). Tidak ada short-selling.",
    )
    initial_capital: float = Field(10_000.0, gt=0)
    transaction_cost_pct: float = Field(0.0, ge=0, lt=1)
    slippage_pct: float = Field(0.0, ge=0, lt=1)
    feature_names: list[str] | None = None
    include_trades: bool = Field(
        False,
        description="Kalau True, response juga menyertakan trades/trade_stats (lihat TradeReconstructionService).",
    )


class RunReturnPredictionWalkForwardBacktestResponseSchema(BaseModel):
    """Response POST /ml/return-prediction/walk-forward."""

    training_window: int
    prediction_horizon: int
    retrain_every: int
    window_mode: str
    threshold: float

    num_predictions: int
    num_evaluable_predictions: int
    predicted_returns: list[float]
    actual_returns: list[float]
    prediction_indices: list[int]
    ml_mse: float | None
    ml_rmse: float | None
    ml_mae: float | None
    ml_r_squared: float | None

    total_return: float
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float
    max_drawdown: float
    num_trades: int
    win_rate: float
    equity_curve: list[float]

    trades: list[TradeResponseSchema] | None = None
    trade_stats: TradeStatsResponseSchema | None = None


class RunReturnPredictionWalkForwardBacktestHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /ml/return-prediction/walk-forward/historical
    -- SAMA PERSIS dengan RunReturnPredictionWalkForwardBacktestRequestSchema,
    kecuali `features`/`prices` diganti `symbol`/`start_date`/`end_date`
    (fitur & harga diresolusi lewat ResolveHistoricalMlFeaturesUseCase,
    bukan disuplai caller).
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


class RunReturnPredictionWalkForwardBacktestHistoricalResponseSchema(BaseModel):
    """Response POST /ml/return-prediction/walk-forward/historical."""

    status: AnalysisAvailability
    result: RunReturnPredictionWalkForwardBacktestResponseSchema | None
    reason: str | None
    observations_used: int
