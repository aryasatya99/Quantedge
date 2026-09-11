"""
Application DTOs untuk RunMLWalkForwardBacktestUseCase
"""

from dataclasses import dataclass
from datetime import date as date_type

from app.domain.services.ml.ml_dataset_validation_service import MIN_OBSERVATIONS
from app.domain.services.ml.ml_signal_service import DEFAULT_BUY_THRESHOLD, DEFAULT_SELL_THRESHOLD
from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class RunMLWalkForwardBacktestInput:
    """
    Input untuk RunMLWalkForwardBacktestUseCase -- alih-alih caller
    mengirim array harga mentah (seperti POST /ml/train), endpoint ini
    mengambil harga lewat GetHistoricalMarketDataUseCase yang SUDAH ADA
    (symbol + rentang tanggal), pola yang SAMA dengan
    BacktestStrategyFromHistoricalDataUseCase/CAPM historis/Fama-French
    historis.
    """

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
class RunMLWalkForwardBacktestOutput:
    """Output RunMLWalkForwardBacktestUseCase -- lihat AnalysisAvailability."""

    status: AnalysisAvailability
    reason: str | None
    symbol: str
    window_mode: str
    training_window: int
    prediction_horizon: int
    retrain_every: int
    observations_used: int

    # ML metrics -- dihitung dari SELURUH prediksi out-of-sample yang
    # actual_direction-nya sudah diketahui (lihat MLWalkForwardPrediction).
    num_predictions: int
    num_evaluable_predictions: int
    ml_accuracy: float | None
    ml_precision: float | None
    ml_recall: float | None
    ml_f1_score: float | None
    ml_roc_auc: float | None

    # Trading metrics -- SEPENUHNYA dihitung oleh BacktestingService yang
    # sudah ada (lihat MLWalkForwardStrategyAdapter), TIDAK dihitung ulang
    # di sini.
    total_return: float | None
    annualized_return: float | None
    annualized_volatility: float | None
    sharpe_ratio: float | None
    max_drawdown: float | None
    num_trades: int | None
    win_rate: float | None
    equity_curve: list[float] | None
