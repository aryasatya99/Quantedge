"""
Presentation Schemas: Portfolio Theory Request & Response
"""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field

from app.domain.value_objects.analysis_availability import AnalysisAvailability

_FinitePortfolioValue = Annotated[float, Field(allow_inf_nan=False)]


class AnalyzeCapmRequestSchema(BaseModel):
    """Request body untuk POST /portfolio-theory/capm."""

    asset_returns: list[float] = Field(..., min_length=2)
    market_returns: list[float] = Field(..., min_length=2)
    risk_free_rate: float = Field(0.02, description="Risk-free rate tahunan, misal 0.02 = 2%")


class AnalyzeCapmResponseSchema(BaseModel):
    """Response hasil analisis CAPM."""

    beta: float
    expected_return: float
    alpha: float


class AnalyzeCapmHistoricalRequestSchema(BaseModel):
    """Request body untuk POST /portfolio-theory/capm/historical."""

    asset_symbol: str = Field(..., max_length=20)
    market_symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    risk_free_rate: float = Field(
        0.02,
        description="Risk-free rate tahunan (mis. 0.02 = 2%) -- TIDAK diresolusi dari data "
        "historis, aplikasi ini tidak menyimpan deret risk-free rate historis.",
    )


class AnalyzeCapmHistoricalResponseSchema(BaseModel):
    """Response POST /portfolio-theory/capm/historical."""

    status: AnalysisAvailability
    result: AnalyzeCapmResponseSchema | None
    reason: str | None
    observations_used: int


class OptimizePortfolioRequestSchema(BaseModel):
    """Request body untuk POST /portfolio-theory/optimize."""

    returns_matrix: list[list[float]] = Field(..., description="Matriks return: baris=waktu, kolom=aset")
    optimization_type: str = Field("min_variance", pattern="^(min_variance|max_sharpe|risk_parity)$")
    risk_free_rate: float = Field(0.02)


class OptimizePortfolioResponseSchema(BaseModel):
    """
    Response hasil optimasi portfolio. `risk_contributions`/
    `normalized_risk_contributions` HANYA terisi untuk
    optimization_type="risk_parity" (Milestone 17).
    """

    weights: list[float]
    expected_return: float
    volatility: float
    sharpe_ratio: float
    risk_contributions: list[float] | None = None
    normalized_risk_contributions: list[float] | None = None


class OptimizePortfolioHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /portfolio-theory/optimize/historical --
    SAMA PERSIS dengan OptimizePortfolioRequestSchema, kecuali
    `returns_matrix` diganti `symbols` (>=2, N-symbol) +
    `start_date`/`end_date` (return diresolusi lewat
    ResolveHistoricalPortfolioReturnsUseCase, bukan disuplai caller).
    """

    symbols: list[str] = Field(..., min_length=2, max_length=20)
    start_date: date
    end_date: date
    optimization_type: str = Field("min_variance", pattern="^(min_variance|max_sharpe|risk_parity)$")
    risk_free_rate: float = Field(0.02)


class OptimizePortfolioHistoricalResponseSchema(BaseModel):
    """Response POST /portfolio-theory/optimize/historical."""

    status: AnalysisAvailability
    result: OptimizePortfolioResponseSchema | None
    reason: str | None
    observations_used: int


class EfficientFrontierRequestSchema(BaseModel):
    """Request body untuk POST /portfolio-theory/efficient-frontier."""

    returns_matrix: list[list[float]]
    num_points: int = Field(20, gt=1, le=100)


class EfficientFrontierPointResponseSchema(BaseModel):
    """Response satu titik Efficient Frontier."""

    target_return: float
    volatility: float
    weights: list[float]


class EfficientFrontierHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /portfolio-theory/efficient-frontier/historical
    -- SAMA PERSIS dengan EfficientFrontierRequestSchema, symbol-based.
    """

    symbols: list[str] = Field(..., min_length=2, max_length=20)
    start_date: date
    end_date: date
    num_points: int = Field(20, gt=1, le=100)


class EfficientFrontierHistoricalResponseSchema(BaseModel):
    """Response POST /portfolio-theory/efficient-frontier/historical."""

    status: AnalysisAvailability
    result: list[EfficientFrontierPointResponseSchema] | None
    reason: str | None
    observations_used: int


class AnalyzePortfolioMetricsRequestSchema(BaseModel):
    """
    Request body untuk POST /portfolio-theory/metrics -- mengevaluasi
    SATU portfolio dengan bobot yang SUDAH ditentukan caller (beda dari
    /optimize atau /efficient-frontier yang MENCARI bobot optimal).
    """

    returns_matrix: list[list[_FinitePortfolioValue]] = Field(
        ..., min_length=2, description="Matriks return: baris=waktu, kolom=aset"
    )
    weights: list[_FinitePortfolioValue] = Field(
        ...,
        min_length=1,
        description="Bobot portfolio, HARUS berjumlah 1.0 (Σw=1) dan long-only (>=0, "
        "short-selling belum didukung -- sama dengan constraint /optimize).",
    )
    risk_free_rate: float = Field(0.02, description="Risk-free rate tahunan, misal 0.02 = 2%")


class AnalyzePortfolioMetricsResponseSchema(BaseModel):
    """Response evaluasi metrik portfolio."""

    expected_return: float
    variance: float
    volatility: float
    sharpe_ratio: float
    covariance_matrix: list[list[float]]
    correlation_matrix: list[list[float]]


class AnalyzePortfolioMetricsHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /portfolio-theory/metrics/historical --
    SAMA PERSIS dengan AnalyzePortfolioMetricsRequestSchema,
    symbol-based. `weights` TETAP disuplai caller (bobot yang ingin
    DIEVALUASI, BUKAN dicari).
    """

    symbols: list[str] = Field(..., min_length=2, max_length=20)
    start_date: date
    end_date: date
    weights: list[_FinitePortfolioValue] = Field(
        ...,
        min_length=2,
        description="Bobot portfolio (1:1 urutan dengan `symbols`), HARUS berjumlah 1.0 "
        "(Σw=1) dan long-only (>=0).",
    )
    risk_free_rate: float = Field(0.02, description="Risk-free rate tahunan, misal 0.02 = 2%")


class AnalyzePortfolioMetricsHistoricalResponseSchema(BaseModel):
    """Response POST /portfolio-theory/metrics/historical."""

    status: AnalysisAvailability
    result: AnalyzePortfolioMetricsResponseSchema | None
    reason: str | None
    observations_used: int


class RebalanceEventResponseSchema(BaseModel):
    """Satu kejadian rebalance -- lihat RebalanceEvent (domain entity)."""

    date: date
    reason: str
    turnover: float
    cost: float


class RunPortfolioRebalancingHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /portfolio-theory/rebalance/historical
    (Milestone 20). `mode`="PERIODIC" butuh `frequency`, `mode`=
    "THRESHOLD" butuh `threshold`. `initial_weights` opsional (default
    = `target_weights`, portfolio dimulai persis di target). Biaya
    transaksi (`transaction_cost_pct`/`slippage_pct`/`spread_cost_pct`/
    `fixed_fee`) REUSE PERSIS konvensi Milestone 19 -- diterapkan pada
    turnover portfolio-level tiap rebalance event (BUKAN sistem biaya
    baru).
    """

    symbols: list[str] = Field(..., min_length=1, max_length=20)
    start_date: date
    end_date: date
    target_weights: list[_FinitePortfolioValue] = Field(
        ...,
        min_length=1,
        description="Bobot target (1:1 urutan dengan `symbols`), HARUS berjumlah 1.0 (Σw=1) "
        "dan long-only (>=0).",
    )
    mode: str = Field(..., pattern="^(PERIODIC|THRESHOLD)$")
    frequency: str | None = Field(None, pattern="^(MONTHLY|QUARTERLY|YEARLY)$")
    threshold: _FinitePortfolioValue | None = Field(None, ge=0)
    initial_weights: list[_FinitePortfolioValue] | None = Field(None, min_length=1)
    initial_capital: float = Field(10_000.0, gt=0, allow_inf_nan=False)
    transaction_cost_pct: float = Field(0.0, ge=0, lt=1, allow_inf_nan=False)
    slippage_pct: float = Field(0.0, ge=0, lt=1, allow_inf_nan=False)
    spread_cost_pct: float = Field(0.0, ge=0, lt=1, allow_inf_nan=False)
    fixed_fee: float = Field(0.0, ge=0, allow_inf_nan=False)


class RunPortfolioRebalancingResponseSchema(BaseModel):
    """Response hasil simulasi rebalancing (lihat RebalancingResult)."""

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
    events: list[RebalanceEventResponseSchema]


class RunPortfolioRebalancingHistoricalResponseSchema(BaseModel):
    """Response POST /portfolio-theory/rebalance/historical."""

    status: AnalysisAvailability
    result: RunPortfolioRebalancingResponseSchema | None
    reason: str | None
    observations_used: int


class RunFactorRegressionRequestSchema(BaseModel):
    """
    Request body untuk POST /portfolio-theory/factor-model -- regresi
    Generic Multi-Factor Model (R = alpha + F*beta + epsilon) via OLS.
    `factor_returns` bebas ditentukan caller (bukan whitelist, beda
    dari GET/POST /factors yang sudah ada -- lihat FactorRegressionService
    untuk penjelasan perbedaannya). Deret dipakai APA ADANYA (raw atau
    excess return tergantung apa yang caller berikan -- TIDAK ada
    konversi/annualization di sini).
    """

    asset_returns: list[_FinitePortfolioValue] = Field(..., min_length=2)
    factor_returns: dict[str, list[_FinitePortfolioValue]] = Field(
        ...,
        min_length=1,
        description="factor_name -> deret return, HARUS berjumlah observasi yang sama "
        "dengan asset_returns.",
    )


class RunFactorRegressionResponseSchema(BaseModel):
    """Response regresi Generic Multi-Factor Model."""

    alpha: float
    factor_loadings: dict[str, float]
    residuals: list[float]
    predicted_returns: list[float]
    r_squared: float
    adjusted_r_squared: float


class BlackLittermanViewSchema(BaseModel):
    """Satu absolute view investor untuk Black-Litterman."""

    symbol: str = Field(..., max_length=20)
    view_return: _FinitePortfolioValue
    confidence: float = Field(..., gt=0, le=1, description="Keyakinan view, (0, 1] -- 1.0 = paling yakin.")


class RunBlackLittermanRequestSchema(BaseModel):
    """
    Request body untuk POST /portfolio-theory/black-litterman. TIDAK
    ADA sumber market-cap riil di aplikasi ini -- `equilibrium_weights`
    HARUS disuplai caller (lihat BlackLittermanService).
    """

    symbols: list[str] = Field(..., min_length=1, max_length=20)
    returns_matrix: list[list[_FinitePortfolioValue]] = Field(
        ..., description="Matriks return: baris=waktu, kolom=aset (urutan HARUS sama dengan symbols)."
    )
    equilibrium_weights: list[_FinitePortfolioValue] = Field(
        ..., min_length=1, description="Bobot equilibrium/netral (mis. market-cap) -- long-only, sum=1."
    )
    views: list[BlackLittermanViewSchema] = Field(default_factory=list)
    risk_aversion: float = Field(2.5, description="delta -- koefisien risk-aversion pasar, harus > 0.")
    tau: float = Field(0.05, description="Skalar ketidakpastian estimasi equilibrium, harus > 0.")
    optimization_type: str = Field("max_sharpe", pattern="^(min_variance|max_sharpe)$")
    risk_free_rate: float = Field(0.02)


class RunBlackLittermanResponseSchema(BaseModel):
    """Response POST /portfolio-theory/black-litterman."""

    symbols: list[str]
    equilibrium_weights: list[float]
    equilibrium_returns: list[float]
    posterior_returns: list[float]
    risk_aversion: float
    tau: float
    views: list[BlackLittermanViewSchema]
    weights: list[float]
    expected_return: float
    volatility: float
    sharpe_ratio: float


class RunBlackLittermanHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /portfolio-theory/black-litterman/historical
    -- SAMA PERSIS RunBlackLittermanRequestSchema, kecuali
    `returns_matrix` diganti `start_date`/`end_date` (returns_matrix
    diresolusi lewat Historical Market Data infra yang sudah ada).
    """

    symbols: list[str] = Field(..., min_length=2, max_length=20)
    start_date: date
    end_date: date
    equilibrium_weights: list[_FinitePortfolioValue] = Field(..., min_length=1)
    views: list[BlackLittermanViewSchema] = Field(default_factory=list)
    risk_aversion: float = Field(2.5)
    tau: float = Field(0.05)
    optimization_type: str = Field("max_sharpe", pattern="^(min_variance|max_sharpe)$")
    risk_free_rate: float = Field(0.02)


class RunBlackLittermanHistoricalResponseSchema(BaseModel):
    """Response POST /portfolio-theory/black-litterman/historical."""

    status: AnalysisAvailability
    result: RunBlackLittermanResponseSchema | None
    reason: str | None
    observations_used: int
