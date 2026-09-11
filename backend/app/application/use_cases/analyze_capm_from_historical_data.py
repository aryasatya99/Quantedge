"""
Use Case: AnalyzeCapmFromHistoricalDataUseCase

Titik integrasi CAPM <-> Historical Market Data infra. TIDAK ada
kalkulasi CAPM baru di sini -- use case ini HANYA: (1) mengambil deret
return asset & benchmark lewat GetReturnSeriesUseCase (reuse penuh,
infra yang sama dipakai Factor Model), (2) menyelaraskan kedua deret
by date (ReturnSeriesService.align -- irisan tanggal, tidak pernah
forward-fill/interpolasi), lalu (3) memanggil AnalyzeCapmUseCase yang
SUDAH ADA (yang memanggil CAPMService yang sudah ada) -- sama persis
dengan alur raw-array yang sudah ada, hanya sumber array-nya berbeda.

RISK-FREE RATE: TETAP parameter langsung dari caller (default 0.02),
BUKAN diresolusi dari data historis -- aplikasi ini tidak menyimpan
deret risk-free rate historis apa pun (tidak ada vendor T-Bill/SOFR
yang terintegrasi). Mengarang deret risk-free historis dilarang keras
oleh brief task ("do not fabricate ... risk-free data"), jadi kontrak
lama (risk_free_rate sebagai angka tunggal yang di-supply caller)
dipertahankan apa adanya.

Kegagalan resolusi historis (mis. Massive rate limit/auth/network,
symbol tidak valid, observasi kurang setelah alignment) TIDAK melempar exception ke
caller -- dikembalikan sebagai status UNAVAILABLE + reason yang jelas,
konsisten dengan pola Factor Model.
"""

from app.application.dto.historical_market_data_dto import GetReturnSeriesInput
from app.application.dto.portfolio_theory_dto import (
    AnalyzeCapmFromHistoricalDataInput,
    AnalyzeCapmFromHistoricalDataOutput,
    AnalyzeCapmInput,
)
from app.application.use_cases.analyze_capm import AnalyzeCapmUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.services.return_series_service import ReturnSeriesService
from app.domain.value_objects.analysis_availability import AnalysisAvailability

_MIN_ALIGNED_OBSERVATIONS = 2


class AnalyzeCapmFromHistoricalDataUseCase:
    """Use case untuk menjalankan CAPM dari symbol + rentang tanggal (bukan array mentah)."""

    def __init__(
        self,
        get_return_series_use_case: GetReturnSeriesUseCase,
        analyze_capm_use_case: AnalyzeCapmUseCase | None = None,
    ) -> None:
        self._get_return_series_use_case = get_return_series_use_case
        self._analyze_capm_use_case = analyze_capm_use_case or AnalyzeCapmUseCase()

    async def execute(
        self, input_data: AnalyzeCapmFromHistoricalDataInput
    ) -> AnalyzeCapmFromHistoricalDataOutput:
        try:
            asset_result = await self._get_return_series_use_case.execute(
                GetReturnSeriesInput(
                    symbol=input_data.asset_symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
            market_result = await self._get_return_series_use_case.execute(
                GetReturnSeriesInput(
                    symbol=input_data.market_symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError as exc:
            return AnalyzeCapmFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
            )

        aligned_asset, aligned_market = ReturnSeriesService.align(
            asset_result.dates, asset_result.returns, market_result.dates, market_result.returns
        )

        if len(aligned_asset) < _MIN_ALIGNED_OBSERVATIONS:
            return AnalyzeCapmFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(aligned_asset)} overlapping trading date(s) between "
                    f"{input_data.asset_symbol} and {input_data.market_symbol} in the requested "
                    f"range -- at least {_MIN_ALIGNED_OBSERVATIONS} are required for CAPM."
                ),
                observations_used=len(aligned_asset),
            )

        capm_output = self._analyze_capm_use_case.execute(
            AnalyzeCapmInput(
                asset_returns=aligned_asset,
                market_returns=aligned_market,
                risk_free_rate=input_data.risk_free_rate,
            )
        )

        return AnalyzeCapmFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=capm_output,
            reason=None,
            observations_used=len(aligned_asset),
        )
