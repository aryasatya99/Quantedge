"""
Application DTOs untuk Kelly Criterion Use Case
"""

from dataclasses import dataclass
from datetime import date as date_type

from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class CalculateKellyInput:
    """Input untuk CalculateKellyUseCase."""

    mode: str
    win_probability: float | None = None
    win_loss_ratio: float | None = None
    expected_return: float | None = None
    variance: float | None = None


@dataclass(frozen=True)
class CalculateKellyOutput:
    """Output hasil kalkulasi Kelly."""

    kelly_fraction: float
    half_kelly_fraction: float
    expected_growth_rate: float


@dataclass(frozen=True)
class CalculateKellyFromHistoricalDataInput:
    """
    Input untuk CalculateKellyFromHistoricalDataUseCase -- HANYA mode
    continuous (f* = mu/sigma^2, lihat KellyCriterionService.continuous_kelly)
    yang didukung dari data historis: `expected_return`/`variance`
    diturunkan langsung (mean/variance PER-PERIODE, TIDAK diannualisasi --
    formula continuous Kelly yang sudah ada tidak punya konvensi periode
    waktu eksplisit, jadi statistik return apa adanya sesuai granularitas
    data historis dipakai langsung, bukan diasumsikan). Mode binary TIDAK
    didukung di sini -- win_probability/win_loss_ratio adalah statistik
    taruhan diskrit yang tidak bisa diturunkan dari deret return kontinu
    tanpa mengarang ambang batas win/lose yang tidak ada di formula
    aslinya (lihat brief task: jangan memperkenalkan metodologi Kelly baru).
    """

    symbol: str
    start_date: date_type
    end_date: date_type


@dataclass(frozen=True)
class CalculateKellyFromHistoricalDataOutput:
    """
    Output CalculateKellyFromHistoricalDataUseCase -- lihat AnalysisAvailability.

    `expected_return`/`variance` disertakan (bukan disembunyikan) supaya
    caller tahu persis statistik riil apa yang diturunkan dari data
    historis dan diberikan ke KellyCriterionService.continuous_kelly yang
    sudah ada.
    """

    status: AnalysisAvailability
    result: CalculateKellyOutput | None
    reason: str | None
    observations_used: int
    expected_return: float | None
    variance: float | None
