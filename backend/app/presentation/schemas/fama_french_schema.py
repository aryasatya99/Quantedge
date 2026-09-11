"""
Presentation Schemas: Fama-French Request & Response
"""

from datetime import date

from pydantic import BaseModel, Field

from app.domain.value_objects.analysis_availability import AnalysisAvailability


class EstimateFamaFrenchRequestSchema(BaseModel):
    """Request body untuk POST /fama-french/estimate."""

    asset_excess_returns: list[float] = Field(..., min_length=10)
    market_excess_returns: list[float] = Field(..., min_length=10)
    smb_returns: list[float] = Field(..., min_length=10)
    hml_returns: list[float] = Field(..., min_length=10)


class EstimateFamaFrenchResponseSchema(BaseModel):
    """Response hasil estimasi Fama-French."""

    alpha: float
    beta_market: float
    beta_smb: float
    beta_hml: float
    residuals: list[float]
    predicted_returns: list[float]
    r_squared: float
    adjusted_r_squared: float


class EstimateFamaFrenchHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /fama-french/estimate/historical.

    `smb_returns`/`hml_returns` opsional -- TIDAK bisa diresolusi
    otomatis (lihat EstimateFamaFrenchFromHistoricalDataUseCase). Kalau
    tidak disertakan, response akan berstatus UNAVAILABLE.
    """

    asset_symbol: str = Field(..., max_length=20)
    market_symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    risk_free_rate: float = Field(0.02, description="Risk-free rate tahunan, misal 0.02 = 2%")
    smb_returns: list[float] | None = None
    hml_returns: list[float] | None = None


class EstimateFamaFrenchHistoricalResponseSchema(BaseModel):
    """Response POST /fama-french/estimate/historical."""

    status: AnalysisAvailability
    result: EstimateFamaFrenchResponseSchema | None
    reason: str | None
    observations_used: int


class EstimateFamaFrenchFiveFactorRequestSchema(BaseModel):
    """Request body untuk POST /fama-french/five-factor/estimate."""

    asset_excess_returns: list[float] = Field(..., min_length=10)
    market_excess_returns: list[float] = Field(..., min_length=10)
    smb_returns: list[float] = Field(..., min_length=10)
    hml_returns: list[float] = Field(..., min_length=10)
    rmw_returns: list[float] = Field(..., min_length=10)
    cma_returns: list[float] = Field(..., min_length=10)


class EstimateFamaFrenchFiveFactorResponseSchema(BaseModel):
    """Response hasil estimasi Fama-French 5-Factor."""

    alpha: float
    beta_market: float
    beta_smb: float
    beta_hml: float
    beta_rmw: float
    beta_cma: float
    residuals: list[float]
    predicted_returns: list[float]
    r_squared: float
    adjusted_r_squared: float


class EstimateFamaFrenchFiveFactorHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /fama-french/five-factor/estimate/historical.

    `smb_returns`/`hml_returns`/`rmw_returns`/`cma_returns` opsional --
    TIDAK bisa diresolusi otomatis (lihat
    EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase). Kalau salah
    satu tidak disertakan, response akan berstatus UNAVAILABLE.
    """

    asset_symbol: str = Field(..., max_length=20)
    market_symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    risk_free_rate: float = Field(0.02, description="Risk-free rate tahunan, misal 0.02 = 2%")
    smb_returns: list[float] | None = None
    hml_returns: list[float] | None = None
    rmw_returns: list[float] | None = None
    cma_returns: list[float] | None = None


class EstimateFamaFrenchFiveFactorHistoricalResponseSchema(BaseModel):
    """Response POST /fama-french/five-factor/estimate/historical."""

    status: AnalysisAvailability
    result: EstimateFamaFrenchFiveFactorResponseSchema | None
    reason: str | None
    observations_used: int
