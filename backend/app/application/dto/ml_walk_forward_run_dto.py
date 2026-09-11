"""
Application DTOs untuk MLWalkForwardRun Use Cases (save/get/list)
"""

import uuid
from dataclasses import dataclass
from datetime import date as date_type, datetime

from app.domain.services.ml.ml_dataset_validation_service import MIN_OBSERVATIONS
from app.domain.services.ml.ml_signal_service import DEFAULT_BUY_THRESHOLD, DEFAULT_SELL_THRESHOLD
from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class SaveMLWalkForwardRunInput:
    """Input untuk SaveMLWalkForwardRunUseCase -- SAMA dengan RunMLWalkForwardBacktestInput + user_id."""

    user_id: uuid.UUID
    symbol: str
    start_date: date_type
    end_date: date_type
    training_window: int = 252
    prediction_horizon: int = 1
    retrain_every: int = 20
    min_training_observations: int = MIN_OBSERVATIONS
    window_mode: str = "rolling"
    buy_threshold: float = DEFAULT_BUY_THRESHOLD
    sell_threshold: float = DEFAULT_SELL_THRESHOLD
    initial_capital: float = 10_000.0
    transaction_cost_pct: float = 0.0
    model_name: str = "xgboost_signal_v1"
    model_version: str = "1.0"


@dataclass(frozen=True)
class MLWalkForwardRunOutput:
    """Output MLWalkForwardRun -- dipakai oleh save/get/list use cases."""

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
