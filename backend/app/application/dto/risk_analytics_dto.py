"""
Application DTOs untuk Risk Analytics Use Cases
"""

from dataclasses import dataclass
from datetime import date as date_type

from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class CalculateVarInput:
    """Input untuk CalculateVarUseCase."""

    returns: list[float]
    confidence_level: float


@dataclass(frozen=True)
class CalculateVarOutput:
    """Output berisi berbagai metrik VaR."""

    historical_var: float
    parametric_var: float
    conditional_var: float


@dataclass(frozen=True)
class CalculateVarFromHistoricalDataInput:
    """
    Input untuk CalculateVarFromHistoricalDataUseCase -- alih-alih
    caller mengirim array return mentah, cukup kirim symbol + rentang
    tanggal. Historical Market Data infra (lewat GetReturnSeriesUseCase)
    yang mengambil & menghitung return-nya -- rumus VaR itu sendiri
    (RiskAnalyticsService) SAMA PERSIS, tidak diubah sama sekali.
    """

    symbol: str
    start_date: date_type
    end_date: date_type
    confidence_level: float = 0.95


@dataclass(frozen=True)
class CalculateVarFromHistoricalDataOutput:
    """Output CalculateVarFromHistoricalDataUseCase -- lihat AnalysisAvailability."""

    status: AnalysisAvailability
    result: CalculateVarOutput | None
    reason: str | None
    observations_used: int


@dataclass(frozen=True)
class RunMonteCarloInput:
    """Input untuk RunMonteCarloUseCase."""

    initial_price: float
    expected_return: float
    volatility: float
    time_horizon_years: float
    num_simulations: int


@dataclass(frozen=True)
class RunMonteCarloOutput:
    """Output hasil simulasi Monte Carlo."""

    mean_final_price: float
    median_final_price: float
    percentile_5: float
    percentile_95: float
    var_95: float
    probability_of_loss: float


@dataclass(frozen=True)
class RunMonteCarloFromHistoricalDataInput:
    """
    Input untuk RunMonteCarloFromHistoricalDataUseCase -- `initial_price`,
    `expected_return`, `volatility` TIDAK disuplai caller lagi, melainkan
    diturunkan dari harga & return historis riil (symbol + rentang
    tanggal) lewat Historical Market Data infra yang sudah ada. Simulasi
    GBM itu sendiri (MonteCarloService) SAMA PERSIS, tidak diubah.
    """

    symbol: str
    start_date: date_type
    end_date: date_type
    time_horizon_years: float = 1.0
    num_simulations: int = 10_000


@dataclass(frozen=True)
class RunMonteCarloFromHistoricalDataOutput:
    """
    Output RunMonteCarloFromHistoricalDataUseCase -- lihat AnalysisAvailability.

    `initial_price`/`expected_return`/`volatility` disertakan (bukan
    disembunyikan) supaya caller tahu persis parameter GBM riil apa yang
    diturunkan dari data historis dan diberikan ke MonteCarloService yang
    sudah ada -- transparansi, bukan black box.
    """

    status: AnalysisAvailability
    result: RunMonteCarloOutput | None
    reason: str | None
    observations_used: int
    initial_price: float | None
    expected_return: float | None
    volatility: float | None


@dataclass(frozen=True)
class StressTestOutput:
    """Output satu hasil stress test."""

    scenario: str
    price_shock_percent: float
    portfolio_value_before: float
    portfolio_value_after: float
    absolute_loss: float
    percent_loss: float


@dataclass(frozen=True)
class RunStressTestFromHistoricalDataInput:
    """
    Input untuk RunStressTestFromHistoricalDataUseCase (Milestone 15) --
    alih-alih caller menyuplai `portfolio_value` secara manual (GET
    /risk/stress-test), `portfolio_value` DITURUNKAN dari harga
    penutupan RIIL PALING BARU dalam rentang tanggal yang diminta
    (`shares * last_close`) -- skenario shock itu sendiri (persentase
    historis 2008/COVID/dot-com/flash crash) TIDAK berubah sama sekali,
    hanya titik awal portfolio_value-nya yang sekarang berbasis data
    riil, bukan angka yang diketik manual.
    """

    symbol: str
    start_date: date_type
    end_date: date_type
    shares: float


@dataclass(frozen=True)
class RunStressTestFromHistoricalDataOutput:
    """Output RunStressTestFromHistoricalDataUseCase -- lihat AnalysisAvailability."""

    status: AnalysisAvailability
    result: list[StressTestOutput] | None
    reason: str | None
    observations_used: int
    # Harga penutupan riil terakhir yang dipakai untuk menurunkan
    # portfolio_value (`shares * last_close`) -- None kalau UNAVAILABLE.
    # Diekspos supaya caller tahu PERSIS basis nilai portfolio yang
    # dipakai, TIDAK PERNAH tersembunyi.
    last_close: float | None = None
    portfolio_value: float | None = None
