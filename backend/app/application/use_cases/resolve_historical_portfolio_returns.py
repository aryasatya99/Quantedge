"""
Application Helper: ResolveHistoricalPortfolioReturnsUseCase

Logika resolusi symbol list + rentang tanggal -> `returns_matrix` SIAP
PAKAI untuk Portfolio Optimization/Efficient Frontier/Portfolio
Metrics -- di-EKSTRAK sebagai helper KECIL yang di-reuse oleh SEMUA
tiga historical-data use case (SAMA persis pola
ResolveHistoricalMlFeaturesUseCase yang sudah dipakai ML Walk-Forward/
Comparison historical) -- TIDAK ADA engine optimasi/kalkulasi
portfolio baru di sini sama sekali.

ALUR:
1. Untuk SETIAP symbol, panggil GetReturnSeriesUseCase yang SUDAH ADA
   (reuse penuh, SAMA infra dipakai CAPM historical) -- SATU per
   symbol, DIJALANKAN BERURUTAN (bukan asyncio.gather -- SQLAlchemy
   AsyncSession per-request TIDAK aman dipakai oleh >1 coroutine
   konkuren pada session yang sama, lihat bug Milestone 9 di
   run_monte_carlo_from_historical_data.py -- TIDAK BOLEH diulang di
   sini).
2. Selaraskan SELURUH deret return lewat ReturnSeriesService.align_many
   yang SUDAH ADA (generalisasi N-ary dari align() yang sudah dipakai
   CAPM/Fama-French 2-symbol -- irisan tanggal murni, TIDAK PERNAH
   forward-fill/interpolasi).
3. Kegagalan resolusi SATU symbol mana pun (Massive rate limit/auth/
   network, symbol tidak valid) TIDAK melempar exception -- seluruh
   resolusi dikembalikan sebagai UNAVAILABLE + reason yang jelas,
   konsisten dengan pola historical-data use case lain yang sudah ada.

TIDAK ADA fabrikasi apa pun -- kalau symbol tidak valid atau observasi
overlap tidak cukup, `returns_matrix` TIDAK PERNAH dikembalikan
sebagian/dikarang.
"""

from dataclasses import dataclass
from datetime import date

from app.application.dto.historical_market_data_dto import GetReturnSeriesInput
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.services.return_series_service import ReturnSeriesService

# Sama dengan _MIN_ALIGNED_OBSERVATIONS yang sudah dipakai
# AnalyzeCapmFromHistoricalDataUseCase (2-symbol) -- minimal 2
# observasi overlap supaya covariance/variance terdefinisi.
_MIN_ALIGNED_OBSERVATIONS = 2


@dataclass(frozen=True)
class HistoricalPortfolioReturnsResolution:
    """
    Hasil resolusi -- `returns_matrix` None kalau resolusi gagal
    (`reason` terisi, TIDAK PERNAH kosong tanpa penjelasan).
    """

    returns_matrix: list[list[float]] | None
    reason: str | None
    observations_used: int


@dataclass(frozen=True)
class HistoricalPortfolioReturnsResolutionWithDates:
    """
    SAMA PERSIS dengan `HistoricalPortfolioReturnsResolution` di atas,
    PLUS `dates` (tanggal irisan, 1:1 baris dengan `returns_matrix`) --
    dibutuhkan Portfolio Rebalancing (Milestone 20) untuk deteksi batas
    periode kalender (bulanan/kuartalan/tahunan), yang TIDAK dibutuhkan
    Portfolio Optimization/Efficient Frontier/Portfolio Metrics
    (makanya `HistoricalPortfolioReturnsResolution` original TIDAK
    diubah -- method/dataclass ini murni ADITIF, lihat `execute_with_dates`).
    """

    dates: list[date] | None
    returns_matrix: list[list[float]] | None
    reason: str | None
    observations_used: int


class ResolveHistoricalPortfolioReturnsUseCase:
    """Helper untuk meresolusi returns_matrix N-symbol dari daftar symbol + rentang tanggal."""

    def __init__(self, get_return_series_use_case: GetReturnSeriesUseCase) -> None:
        self._get_return_series_use_case = get_return_series_use_case

    async def _fetch_all_series(
        self, symbols: list[str], start_date: date, end_date: date
    ) -> tuple[list[tuple[list[date], list[float]]] | None, str | None]:
        series: list[tuple[list[date], list[float]]] = []

        for symbol in symbols:
            try:
                result = await self._get_return_series_use_case.execute(
                    GetReturnSeriesInput(symbol=symbol, start_date=start_date, end_date=end_date)
                )
            except DomainError as exc:
                return None, f"{symbol}: {exc}"
            series.append((result.dates, result.returns))

        return series, None

    async def execute(
        self, symbols: list[str], start_date: date, end_date: date
    ) -> HistoricalPortfolioReturnsResolution:
        series, reason = await self._fetch_all_series(symbols, start_date, end_date)
        if series is None:
            return HistoricalPortfolioReturnsResolution(
                returns_matrix=None, reason=reason, observations_used=0
            )

        returns_matrix = ReturnSeriesService.align_many(series)

        if len(returns_matrix) < _MIN_ALIGNED_OBSERVATIONS:
            return HistoricalPortfolioReturnsResolution(
                returns_matrix=None,
                reason=(
                    f"Only {len(returns_matrix)} overlapping trading date(s) across "
                    f"{', '.join(symbols)} in the requested range -- at least "
                    f"{_MIN_ALIGNED_OBSERVATIONS} are required."
                ),
                observations_used=len(returns_matrix),
            )

        return HistoricalPortfolioReturnsResolution(
            returns_matrix=returns_matrix,
            reason=None,
            observations_used=len(returns_matrix),
        )

    async def execute_with_dates(
        self, symbols: list[str], start_date: date, end_date: date
    ) -> HistoricalPortfolioReturnsResolutionWithDates:
        """SAMA PERSIS `execute()` di atas, PLUS tanggal irisan -- lihat docstring dataclass."""
        series, reason = await self._fetch_all_series(symbols, start_date, end_date)
        if series is None:
            return HistoricalPortfolioReturnsResolutionWithDates(
                dates=None, returns_matrix=None, reason=reason, observations_used=0
            )

        dates, returns_matrix = ReturnSeriesService.align_many_with_dates(series)

        if len(returns_matrix) < _MIN_ALIGNED_OBSERVATIONS:
            return HistoricalPortfolioReturnsResolutionWithDates(
                dates=None,
                returns_matrix=None,
                reason=(
                    f"Only {len(returns_matrix)} overlapping trading date(s) across "
                    f"{', '.join(symbols)} in the requested range -- at least "
                    f"{_MIN_ALIGNED_OBSERVATIONS} are required."
                ),
                observations_used=len(returns_matrix),
            )

        return HistoricalPortfolioReturnsResolutionWithDates(
            dates=dates,
            returns_matrix=returns_matrix,
            reason=None,
            observations_used=len(returns_matrix),
        )
