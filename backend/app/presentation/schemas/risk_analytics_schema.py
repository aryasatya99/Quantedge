"""
Presentation Schemas: Risk Analytics Request & Response
"""

from datetime import date

from pydantic import BaseModel, Field

from app.domain.value_objects.analysis_availability import AnalysisAvailability


class CalculateVarRequestSchema(BaseModel):
    """Request body untuk POST /risk/var."""

    returns: list[float] = Field(..., min_length=2, description="Array return historis (desimal, misal 0.01 = 1%)")
    confidence_level: float = Field(0.95, gt=0, lt=1, description="Confidence level, misal 0.95 = 95%")


class CalculateVarResponseSchema(BaseModel):
    """Response berisi berbagai metrik VaR."""

    historical_var: float
    parametric_var: float
    conditional_var: float


class CalculateVarHistoricalRequestSchema(BaseModel):
    """Request body untuk POST /risk/var/historical."""

    symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    confidence_level: float = Field(0.95, gt=0, lt=1, description="Confidence level, misal 0.95 = 95%")


class CalculateVarHistoricalResponseSchema(BaseModel):
    """Response POST /risk/var/historical."""

    status: AnalysisAvailability
    result: CalculateVarResponseSchema | None
    reason: str | None
    observations_used: int


class RunMonteCarloRequestSchema(BaseModel):
    """Request body untuk POST /risk/monte-carlo."""

    initial_price: float = Field(..., gt=0)
    expected_return: float = Field(..., description="Expected return tahunan, misal 0.08 = 8%")
    volatility: float = Field(..., gt=0, description="Volatilitas tahunan, misal 0.2 = 20%")
    time_horizon_years: float = Field(1.0, gt=0)
    num_simulations: int = Field(10_000, gt=0, le=100_000)


class RunMonteCarloResponseSchema(BaseModel):
    """Response hasil simulasi Monte Carlo."""

    mean_final_price: float
    median_final_price: float
    percentile_5: float
    percentile_95: float
    var_95: float
    probability_of_loss: float


class RunMonteCarloHistoricalRequestSchema(BaseModel):
    """Request body untuk POST /risk/monte-carlo/historical."""

    symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    time_horizon_years: float = Field(1.0, gt=0)
    num_simulations: int = Field(10_000, gt=0, le=100_000)


class RunMonteCarloHistoricalResponseSchema(BaseModel):
    """
    Response POST /risk/monte-carlo/historical. `initial_price`/
    `expected_return`/`volatility` adalah parameter GBM riil yang
    diturunkan dari data historis (bukan disembunyikan) -- lihat
    RunMonteCarloFromHistoricalDataUseCase.
    """

    status: AnalysisAvailability
    result: RunMonteCarloResponseSchema | None
    reason: str | None
    observations_used: int
    initial_price: float | None
    expected_return: float | None
    volatility: float | None


class StressTestResponseSchema(BaseModel):
    """Response satu hasil stress test."""

    scenario: str
    price_shock_percent: float
    portfolio_value_before: float
    portfolio_value_after: float
    absolute_loss: float
    percent_loss: float


class RunStressTestHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /risk/stress-test/historical -- symbol +
    rentang tanggal + `shares`, alih-alih `portfolio_value` manual (GET
    /risk/stress-test). `portfolio_value` diturunkan dari harga
    penutupan riil PALING BARU (`shares * last_close`) -- lihat
    RunStressTestFromHistoricalDataUseCase.
    """

    symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    shares: float = Field(..., gt=0, description="Jumlah lembar saham yang dipegang.")


class RunStressTestHistoricalResponseSchema(BaseModel):
    """Response POST /risk/stress-test/historical."""

    status: AnalysisAvailability
    result: list[StressTestResponseSchema] | None
    reason: str | None
    observations_used: int
    last_close: float | None = None
    portfolio_value: float | None = None
