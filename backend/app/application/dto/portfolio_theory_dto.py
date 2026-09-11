"""
Application DTOs untuk Portfolio Theory Use Cases
"""

from dataclasses import dataclass
from datetime import date as date_type

from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class AnalyzeCapmInput:
    """Input untuk AnalyzeCapmUseCase."""

    asset_returns: list[float]
    market_returns: list[float]
    risk_free_rate: float


@dataclass(frozen=True)
class AnalyzeCapmOutput:
    """Output hasil analisis CAPM."""

    beta: float
    expected_return: float
    alpha: float


@dataclass(frozen=True)
class AnalyzeCapmFromHistoricalDataInput:
    """
    Input untuk AnalyzeCapmFromHistoricalDataUseCase -- alih-alih
    caller mengirim array return mentah, cukup kirim symbol + rentang
    tanggal. `risk_free_rate` TETAP parameter langsung (bukan
    diresolusi dari data historis) karena aplikasi ini tidak menyimpan
    deret risk-free rate historis apa pun -- lihat docstring use case.
    """

    asset_symbol: str
    market_symbol: str
    start_date: date_type
    end_date: date_type
    risk_free_rate: float = 0.02


@dataclass(frozen=True)
class AnalyzeCapmFromHistoricalDataOutput:
    """Output AnalyzeCapmFromHistoricalDataUseCase -- lihat AnalysisAvailability."""

    status: AnalysisAvailability
    result: AnalyzeCapmOutput | None
    reason: str | None
    observations_used: int


@dataclass(frozen=True)
class OptimizePortfolioInput:
    """Input untuk OptimizePortfolioUseCase."""

    returns_matrix: list[list[float]]
    optimization_type: str
    risk_free_rate: float


@dataclass(frozen=True)
class OptimizePortfolioOutput:
    """
    Output hasil optimasi portfolio. `risk_contributions`/
    `normalized_risk_contributions` (Milestone 17) HANYA terisi untuk
    optimization_type="risk_parity" -- None untuk min_variance/
    max_sharpe (lihat PortfolioOptimizationService.risk_parity_portfolio).
    """

    weights: list[float]
    expected_return: float
    volatility: float
    sharpe_ratio: float
    risk_contributions: list[float] | None = None
    normalized_risk_contributions: list[float] | None = None


@dataclass(frozen=True)
class EfficientFrontierInput:
    """Input untuk GetEfficientFrontierUseCase."""

    returns_matrix: list[list[float]]
    num_points: int


@dataclass(frozen=True)
class EfficientFrontierPointOutput:
    """Output satu titik Efficient Frontier."""

    target_return: float
    volatility: float
    weights: list[float]


@dataclass(frozen=True)
class AnalyzePortfolioMetricsInput:
    """
    Input untuk AnalyzePortfolioMetricsUseCase -- mengevaluasi SATU
    portfolio dengan bobot yang SUDAH ditentukan caller (beda dari
    OptimizePortfolioInput/EfficientFrontierInput yang MENCARI bobot
    optimal). weights harus berjumlah 1.0 dan long-only (>=0), sama
    dengan constraint yang sudah ditegakkan PortfolioOptimizationService.
    """

    returns_matrix: list[list[float]]
    weights: list[float]
    risk_free_rate: float


@dataclass(frozen=True)
class AnalyzePortfolioMetricsOutput:
    """Output evaluasi portfolio: expected return, variance, volatility, Sharpe, covariance/correlation matrix."""

    expected_return: float
    variance: float
    volatility: float
    sharpe_ratio: float
    covariance_matrix: list[list[float]]
    correlation_matrix: list[list[float]]


@dataclass(frozen=True)
class OptimizePortfolioFromHistoricalDataInput:
    """
    Input untuk OptimizePortfolioFromHistoricalDataUseCase -- SAMA
    PERSIS dengan OptimizePortfolioInput, kecuali `returns_matrix`
    diganti `symbols` (N-symbol) + `start_date`/`end_date` (return
    diresolusi lewat ResolveHistoricalPortfolioReturnsUseCase, bukan
    disuplai caller).
    """

    symbols: list[str]
    start_date: date_type
    end_date: date_type
    optimization_type: str
    risk_free_rate: float = 0.02


@dataclass(frozen=True)
class OptimizePortfolioFromHistoricalDataOutput:
    """Output OptimizePortfolioFromHistoricalDataUseCase -- pola status/result/reason/observations_used."""

    status: AnalysisAvailability
    result: OptimizePortfolioOutput | None
    reason: str | None
    observations_used: int


@dataclass(frozen=True)
class EfficientFrontierFromHistoricalDataInput:
    """Input untuk GetEfficientFrontierFromHistoricalDataUseCase -- SAMA PERSIS dengan EfficientFrontierInput, symbol-based."""

    symbols: list[str]
    start_date: date_type
    end_date: date_type
    num_points: int = 20


@dataclass(frozen=True)
class EfficientFrontierFromHistoricalDataOutput:
    """Output GetEfficientFrontierFromHistoricalDataUseCase -- pola status/result/reason/observations_used."""

    status: AnalysisAvailability
    result: list[EfficientFrontierPointOutput] | None
    reason: str | None
    observations_used: int


@dataclass(frozen=True)
class AnalyzePortfolioMetricsFromHistoricalDataInput:
    """Input untuk AnalyzePortfolioMetricsFromHistoricalDataUseCase -- SAMA PERSIS dengan AnalyzePortfolioMetricsInput, symbol-based."""

    symbols: list[str]
    start_date: date_type
    end_date: date_type
    weights: list[float]
    risk_free_rate: float = 0.02


@dataclass(frozen=True)
class AnalyzePortfolioMetricsFromHistoricalDataOutput:
    """Output AnalyzePortfolioMetricsFromHistoricalDataUseCase -- pola status/result/reason/observations_used."""

    status: AnalysisAvailability
    result: AnalyzePortfolioMetricsOutput | None
    reason: str | None
    observations_used: int


@dataclass(frozen=True)
class RunFactorRegressionInput:
    """
    Input untuk RunFactorRegressionUseCase -- regresi Generic
    Multi-Factor Model (R = alpha + F*beta + epsilon) via OLS.
    `factor_returns` bebas ditentukan caller (bukan whitelist, beda
    dari /factors/analyze yang sudah ada), urutan key dict dipakai
    sebagai urutan factor_loadings di output.
    """

    asset_returns: list[float]
    factor_returns: dict[str, list[float]]


@dataclass(frozen=True)
class RunFactorRegressionOutput:
    """Output regresi factor: alpha, factor loadings (beta per factor), residuals, R², adjusted R²."""

    alpha: float
    factor_loadings: dict[str, float]
    residuals: list[float]
    predicted_returns: list[float]
    r_squared: float
    adjusted_r_squared: float


@dataclass(frozen=True)
class BlackLittermanViewInput:
    """Satu absolute view investor -- lihat BlackLittermanService untuk transformasi ke P/Q/Omega."""

    symbol: str
    view_return: float
    confidence: float


@dataclass(frozen=True)
class RunBlackLittermanInput:
    """
    Input untuk RunBlackLittermanUseCase (Milestone 18). TIDAK ADA
    sumber market-cap riil di aplikasi ini -- `equilibrium_weights`
    HARUS disuplai caller secara eksplisit (lihat BlackLittermanService
    docstring). `optimization_type` menentukan optimizer EXISTING mana
    (PortfolioOptimizationService) yang dijalankan terhadap posterior
    returns -- HANYA "min_variance"/"max_sharpe" didukung (risk_parity
    tidak memakai expected returns dalam optimasinya, kombinasi dengan
    Black-Litterman tidak bermakna).
    """

    symbols: list[str]
    returns_matrix: list[list[float]]
    equilibrium_weights: list[float]
    views: list[BlackLittermanViewInput]
    risk_aversion: float = 2.5
    tau: float = 0.05
    optimization_type: str = "max_sharpe"
    risk_free_rate: float = 0.02


@dataclass(frozen=True)
class RunBlackLittermanOutput:
    """
    Output RunBlackLittermanUseCase -- komposisi BlackLittermanResult
    (equilibrium_returns/posterior_returns) DENGAN OptimizePortfolioOutput
    (weights/expected_return/volatility/sharpe_ratio) yang SUDAH ADA,
    bukan field yang diduplikasi/dihitung ulang.
    """

    symbols: list[str]
    equilibrium_weights: list[float]
    equilibrium_returns: list[float]
    posterior_returns: list[float]
    risk_aversion: float
    tau: float
    views: list[BlackLittermanViewInput]
    weights: list[float]
    expected_return: float
    volatility: float
    sharpe_ratio: float


@dataclass(frozen=True)
class RunBlackLittermanFromHistoricalDataInput:
    """
    Input untuk RunBlackLittermanFromHistoricalDataUseCase -- SAMA
    PERSIS RunBlackLittermanInput, kecuali `returns_matrix` diganti
    `start_date`/`end_date` (returns_matrix diresolusi lewat
    ResolveHistoricalPortfolioReturnsUseCase yang SUDAH ADA).
    `equilibrium_weights` TETAP harus disuplai caller secara eksplisit
    (TIDAK ADA sumber market-cap riil).
    """

    symbols: list[str]
    start_date: date_type
    end_date: date_type
    equilibrium_weights: list[float]
    views: list[BlackLittermanViewInput]
    risk_aversion: float = 2.5
    tau: float = 0.05
    optimization_type: str = "max_sharpe"
    risk_free_rate: float = 0.02


@dataclass(frozen=True)
class RunBlackLittermanFromHistoricalDataOutput:
    """Output RunBlackLittermanFromHistoricalDataUseCase -- pola status/result/reason/observations_used."""

    status: AnalysisAvailability
    result: RunBlackLittermanOutput | None
    reason: str | None
    observations_used: int


@dataclass(frozen=True)
class RebalanceEventOutput:
    """Satu kejadian rebalance -- lihat domain entity RebalanceEvent."""

    date: date_type
    reason: str
    turnover: float
    cost: float


@dataclass(frozen=True)
class RunPortfolioRebalancingOutput:
    """Output RunPortfolioRebalancingUseCase -- lihat domain entity RebalancingResult."""

    net_equity_curve: list[float]
    gross_equity_curve: list[float]
    total_return: float
    gross_return: float
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float
    sortino_ratio: float
    max_drawdown: float
    num_rebalances: int
    total_turnover: float
    total_transaction_cost: float
    events: list[RebalanceEventOutput]


@dataclass(frozen=True)
class RunPortfolioRebalancingInput:
    """
    Input untuk RunPortfolioRebalancingUseCase -- engine raw
    (dates+returns_matrix SUDAH diresolusi caller, lihat
    RunPortfolioRebalancingFromHistoricalDataUseCase untuk versi
    symbol-based). `mode` "PERIODIC"|"THRESHOLD", `frequency`
    "MONTHLY"|"QUARTERLY"|"YEARLY" (wajib untuk PERIODIC), `threshold`
    (wajib untuk THRESHOLD, >=0).
    """

    dates: list[date_type]
    returns_matrix: list[list[float]]
    target_weights: list[float]
    mode: str
    frequency: str | None = None
    threshold: float | None = None
    initial_weights: list[float] | None = None
    initial_capital: float = 10_000.0
    transaction_cost_pct: float = 0.0
    slippage_pct: float = 0.0
    spread_cost_pct: float = 0.0
    fixed_fee: float = 0.0


@dataclass(frozen=True)
class RunPortfolioRebalancingFromHistoricalDataInput:
    """
    Input untuk RunPortfolioRebalancingFromHistoricalDataUseCase --
    SAMA PERSIS RunPortfolioRebalancingInput, kecuali `dates`+
    `returns_matrix` diganti `symbols`+`start_date`/`end_date`
    (diresolusi lewat ResolveHistoricalPortfolioReturnsUseCase.execute_with_dates
    yang SUDAH ADA, BUKAN fetch per-symbol baru).
    """

    symbols: list[str]
    start_date: date_type
    end_date: date_type
    target_weights: list[float]
    mode: str
    frequency: str | None = None
    threshold: float | None = None
    initial_weights: list[float] | None = None
    initial_capital: float = 10_000.0
    transaction_cost_pct: float = 0.0
    slippage_pct: float = 0.0
    spread_cost_pct: float = 0.0
    fixed_fee: float = 0.0


@dataclass(frozen=True)
class RunPortfolioRebalancingFromHistoricalDataOutput:
    """Output RunPortfolioRebalancingFromHistoricalDataUseCase -- pola status/result/reason/observations_used."""

    status: AnalysisAvailability
    result: RunPortfolioRebalancingOutput | None
    reason: str | None
    observations_used: int
