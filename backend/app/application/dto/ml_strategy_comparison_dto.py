"""
Application DTOs untuk CompareMlStrategyToBaselineUseCase

Reuse LANGSUNG field input yang SAMA dengan
RunReturnPredictionWalkForwardBacktestInput (lihat use case) -- TIDAK
ADA field baru yang menduplikasi input walk-forward yang sudah ada.
"""

from dataclasses import dataclass
from datetime import date

from app.application.dto.backtest_dto import TradeOutput
from app.domain.entities.trade_stats import TradeStats
from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class CompareMlStrategyToBaselineInput:
    """Input untuk CompareMlStrategyToBaselineUseCase."""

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
class CompareMlStrategyToBaselineOutput:
    """
    Output CompareMlStrategyToBaselineUseCase -- perbandingan ML
    walk-forward strategy vs baseline Buy & Hold, DIEVALUASI PADA
    PERIODE/initial_capital/transaction_cost_pct/slippage_pct YANG
    SAMA PERSIS (lihat use case). ML prediction quality (mse/rmse/
    mae/r_squared) TIDAK punya padanan baseline (baseline tidak
    memprediksi apa pun).
    """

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

    ml_trades: list[TradeOutput] | None = None
    ml_trade_stats: TradeStats | None = None
    baseline_trades: list[TradeOutput] | None = None
    baseline_trade_stats: TradeStats | None = None


@dataclass(frozen=True)
class CompareMlStrategyToBaselineFromHistoricalDataInput:
    """
    Input untuk CompareMlStrategyToBaselineFromHistoricalDataUseCase --
    SAMA PERSIS dengan CompareMlStrategyToBaselineInput, kecuali
    `features`/`prices` diganti `symbol`/`start_date`/`end_date` (fitur
    & harga diresolusi lewat ResolveHistoricalMlFeaturesUseCase yang
    SAMA dipakai walk-forward historical, bukan disuplai caller).
    SATU konfigurasi ini dipakai KEDUA sisi (ML & Buy & Hold) --
    TIDAK ADA field terpisah untuk baseline, menjamin kesetaraan
    perbandingan (symbol/periode/cost/slippage identik).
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
class CompareMlStrategyToBaselineFromHistoricalDataOutput:
    """
    Output CompareMlStrategyToBaselineFromHistoricalDataUseCase -- pola
    status/result/reason/observations_used yang SAMA PERSIS dengan
    historical-data use case lain yang sudah ada.
    """

    status: AnalysisAvailability
    result: CompareMlStrategyToBaselineOutput | None
    reason: str | None
    observations_used: int
