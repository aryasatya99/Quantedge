"""
Application DTOs untuk Fama-French Use Case
"""

from dataclasses import dataclass
from datetime import date as date_type

from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class EstimateFamaFrenchInput:
    """Input untuk EstimateFamaFrenchUseCase."""

    asset_excess_returns: list[float]
    market_excess_returns: list[float]
    smb_returns: list[float]
    hml_returns: list[float]


@dataclass(frozen=True)
class EstimateFamaFrenchOutput:
    """Output hasil estimasi Fama-French."""

    alpha: float
    beta_market: float
    beta_smb: float
    beta_hml: float
    residuals: list[float]
    predicted_returns: list[float]
    r_squared: float
    adjusted_r_squared: float


@dataclass(frozen=True)
class EstimateFamaFrenchFromHistoricalDataInput:
    """
    Input untuk EstimateFamaFrenchFromHistoricalDataUseCase.

    `asset_symbol`/`market_symbol`/rentang tanggal dipakai untuk
    meresolusi asset_excess_returns & market_excess_returns lewat
    Historical Market Data infra. `smb_returns`/`hml_returns` TETAP
    HARUS disupply caller secara langsung -- aplikasi ini tidak punya
    integrasi ke dataset Ken French Data Library (SMB/HML) sama sekali,
    jadi TIDAK BISA diresolusi otomatis. Kalau tidak disupply, hasil
    selalu UNAVAILABLE (lihat use case).
    """

    asset_symbol: str
    market_symbol: str
    start_date: date_type
    end_date: date_type
    risk_free_rate: float = 0.02
    smb_returns: list[float] | None = None
    hml_returns: list[float] | None = None


@dataclass(frozen=True)
class EstimateFamaFrenchFromHistoricalDataOutput:
    """Output EstimateFamaFrenchFromHistoricalDataUseCase -- lihat AnalysisAvailability."""

    status: AnalysisAvailability
    result: EstimateFamaFrenchOutput | None
    reason: str | None
    observations_used: int


@dataclass(frozen=True)
class EstimateFamaFrenchFiveFactorInput:
    """Input untuk EstimateFamaFrenchFiveFactorUseCase -- lihat FamaFrenchFiveFactorService untuk konvensi return."""

    asset_excess_returns: list[float]
    market_excess_returns: list[float]
    smb_returns: list[float]
    hml_returns: list[float]
    rmw_returns: list[float]
    cma_returns: list[float]


@dataclass(frozen=True)
class EstimateFamaFrenchFiveFactorOutput:
    """Output hasil estimasi Fama-French 5-Factor."""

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


@dataclass(frozen=True)
class EstimateFamaFrenchFiveFactorFromHistoricalDataInput:
    """
    Input untuk EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase.

    SAMA PERSIS dengan pola EstimateFamaFrenchFromHistoricalDataInput
    (FF3): `asset_symbol`/`market_symbol`/rentang tanggal dipakai untuk
    meresolusi asset_excess_returns & market_excess_returns lewat
    Historical Market Data infra. `smb_returns`/`hml_returns`/
    `rmw_returns`/`cma_returns` TETAP HARUS disuplai caller secara
    langsung -- aplikasi ini tidak punya integrasi ke dataset Ken
    French Data Library (atau setara) sama sekali. Kalau salah satu
    tidak disuplai, hasil selalu UNAVAILABLE.
    """

    asset_symbol: str
    market_symbol: str
    start_date: date_type
    end_date: date_type
    risk_free_rate: float = 0.02
    smb_returns: list[float] | None = None
    hml_returns: list[float] | None = None
    rmw_returns: list[float] | None = None
    cma_returns: list[float] | None = None


@dataclass(frozen=True)
class EstimateFamaFrenchFiveFactorFromHistoricalDataOutput:
    """Output EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase -- lihat AnalysisAvailability."""

    status: AnalysisAvailability
    result: EstimateFamaFrenchFiveFactorOutput | None
    reason: str | None
    observations_used: int
