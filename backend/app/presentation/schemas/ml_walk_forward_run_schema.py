"""
Presentation Schemas: ML Walk-Forward Run (persisted, per-user) Request & Response
"""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.domain.services.ml.ml_dataset_validation_service import MIN_OBSERVATIONS
from app.domain.services.ml.ml_signal_service import DEFAULT_BUY_THRESHOLD, DEFAULT_SELL_THRESHOLD
from app.domain.value_objects.analysis_availability import AnalysisAvailability


class SaveMLWalkForwardRunRequestSchema(BaseModel):
    """Request body untuk POST /ml/backtest/walk-forward/runs."""

    symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    training_window: int = Field(252, gt=0, le=2000)
    prediction_horizon: int = Field(1, gt=0, le=252)
    retrain_every: int = Field(20, gt=0, le=1000)
    min_training_observations: int = Field(MIN_OBSERVATIONS, ge=MIN_OBSERVATIONS, le=2000)
    window_mode: str = Field("rolling", pattern="^(rolling|expanding)$")
    buy_threshold: float = Field(DEFAULT_BUY_THRESHOLD, gt=0, le=1)
    sell_threshold: float = Field(DEFAULT_SELL_THRESHOLD, ge=0, lt=1)
    initial_capital: float = Field(10_000.0, gt=0)
    transaction_cost_pct: float = Field(
        0.0, ge=0, lt=1, description="Biaya transaksi per trade, misal 0.001 = 0.1%"
    )
    model_name: str = Field("xgboost_signal_v1", max_length=64)
    model_version: str = Field("1.0", max_length=32)


class MLWalkForwardRunResponseSchema(BaseModel):
    """Response satu MLWalkForwardRun tersimpan."""

    id: uuid.UUID
    symbol: str
    window_mode: str
    training_window: int
    prediction_horizon: int
    retrain_every: int
    status: AnalysisAvailability
    reason: str | None
    observations_used: int
    num_predictions: int
    num_evaluable_predictions: int
    ml_accuracy: float | None
    ml_precision: float | None
    ml_recall: float | None
    ml_f1_score: float | None
    ml_roc_auc: float | None
    total_return: float | None
    annualized_return: float | None
    annualized_volatility: float | None
    sharpe_ratio: float | None
    max_drawdown: float | None
    num_trades: int | None
    win_rate: float | None
    equity_curve: list[float] | None
    created_at: datetime


class MessageResponseSchema(BaseModel):
    """Response sederhana berisi pesan (dipakai untuk delete)."""

    message: str
