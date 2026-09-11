"""
Application DTOs untuk RunReturnPredictionWalkForwardBacktestUseCase

Raw-array (BUKAN historical-data-based, beda dari
RunMLWalkForwardBacktestInput/klasifikasi) -- `features` & `prices`
disuplai LANGSUNG oleh caller, konsisten dengan
ReturnPredictionService/FactorRegressionService/PortfolioMathService
(TIDAK ADA integrasi historical-data baru; lihat audit: tidak ada
sumber fitur historis yang bisa direuse tanpa fabrikasi).
"""

from dataclasses import dataclass
from datetime import date

from app.application.dto.backtest_dto import TradeOutput
from app.domain.entities.trade_stats import TradeStats
from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class RunReturnPredictionWalkForwardBacktestInput:
    """Input untuk RunReturnPredictionWalkForwardBacktestUseCase."""

    features: list[list[float]]
    prices: list[float]
    training_window: int = 252
    prediction_horizon: int = 1
    retrain_every: int = 20
    min_training_observations: int | None = None
    window_mode: str = "rolling"
    threshold: float = 0.0
    initial_capital: float = 10_000.0
    transaction_cost_pct: float = 0.0
    slippage_pct: float = 0.0
    feature_names: list[str] | None = None
    include_trades: bool = False


@dataclass(frozen=True)
class RunReturnPredictionWalkForwardBacktestOutput:
    """
    Output RunReturnPredictionWalkForwardBacktestUseCase.

    ML metrics -- dihitung dari SELURUH prediksi out-of-sample yang
    actual_return-nya sudah diketahui (evaluable). Trading metrics --
    SEPENUHNYA dihitung oleh BacktestingService yang sudah ada (lihat
    MLWalkForwardStrategyAdapter, di-reuse APA ADANYA), TIDAK dihitung
    ulang di sini.
    """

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

    trades: list[TradeOutput] | None = None
    trade_stats: TradeStats | None = None


@dataclass(frozen=True)
class RunReturnPredictionWalkForwardBacktestFromHistoricalDataInput:
    """
    Input untuk RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase
    -- SAMA PERSIS dengan RunReturnPredictionWalkForwardBacktestInput,
    kecuali `features`/`prices` diganti `symbol`/`start_date`/`end_date`
    (fitur & harga diresolusi lewat ResolveHistoricalMlFeaturesUseCase,
    bukan disuplai caller).
    """

    symbol: str
    start_date: date
    end_date: date
    training_window: int = 252
    prediction_horizon: int = 1
    retrain_every: int = 20
    min_training_observations: int | None = None
    window_mode: str = "rolling"
    threshold: float = 0.0
    initial_capital: float = 10_000.0
    transaction_cost_pct: float = 0.0
    slippage_pct: float = 0.0
    include_trades: bool = False


@dataclass(frozen=True)
class RunReturnPredictionWalkForwardBacktestFromHistoricalDataOutput:
    """
    Output RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase
    -- pola status/result/reason/observations_used yang SAMA PERSIS
    dengan CAPM/Fama-French/Backtest/Research/ML historical-data use
    case yang sudah ada.
    """

    status: AnalysisAvailability
    result: RunReturnPredictionWalkForwardBacktestOutput | None
    reason: str | None
    observations_used: int
