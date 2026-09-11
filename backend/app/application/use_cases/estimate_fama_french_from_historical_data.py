"""
Use Case: EstimateFamaFrenchFromHistoricalDataUseCase

Titik integrasi Fama-French <-> Historical Market Data infra --
TERBATAS pada market_excess_returns & asset_excess_returns saja. SMB
dan HML TIDAK PERNAH diresolusi otomatis di sini -- aplikasi ini tidak
punya sumber data untuk itu (SMB/HML membutuhkan dataset lintas-saham
market cap + book-to-market dari Ken French Data Library, yang tidak
terintegrasi sama sekali). Kalau caller tidak menyuplai smb_returns/
hml_returns secara langsung, hasil SELALU UNAVAILABLE -- tidak pernah
dikarang.

Konversi return -> EXCESS return memakai pendekatan standar
(daily_risk_free = annual_risk_free_rate / 252, excess = return -
daily_risk_free) -- ini rumus, bukan data yang dikarang.

TIDAK ada kalkulasi Fama-French baru di sini -- setelah excess return
diresolusi, use case ini memanggil EstimateFamaFrenchUseCase yang
SUDAH ADA (yang memanggil FamaFrenchService yang sudah ada) apa
adanya.
"""

from app.application.dto.fama_french_dto import (
    EstimateFamaFrenchFromHistoricalDataInput,
    EstimateFamaFrenchFromHistoricalDataOutput,
    EstimateFamaFrenchInput,
)
from app.application.dto.historical_market_data_dto import GetReturnSeriesInput
from app.application.use_cases.estimate_fama_french import EstimateFamaFrenchUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.services.return_series_service import ReturnSeriesService
from app.domain.value_objects.analysis_availability import AnalysisAvailability

_MIN_ALIGNED_OBSERVATIONS = 2
_TRADING_DAYS_PER_YEAR = 252

_SMB_HML_UNAVAILABLE_REASON = (
    "SMB and HML factor return datasets are not available -- this application has no "
    "integration with the Ken French Data Library or any equivalent cross-sectional "
    "factor dataset. Supply smb_returns and hml_returns directly if you have your own "
    "source; they cannot be resolved automatically."
)


class EstimateFamaFrenchFromHistoricalDataUseCase:
    """Use case untuk menjalankan Fama-French dari symbol + rentang tanggal (market/asset saja)."""

    def __init__(
        self,
        get_return_series_use_case: GetReturnSeriesUseCase,
        estimate_fama_french_use_case: EstimateFamaFrenchUseCase | None = None,
    ) -> None:
        self._get_return_series_use_case = get_return_series_use_case
        self._estimate_fama_french_use_case = (
            estimate_fama_french_use_case or EstimateFamaFrenchUseCase()
        )

    async def execute(
        self, input_data: EstimateFamaFrenchFromHistoricalDataInput
    ) -> EstimateFamaFrenchFromHistoricalDataOutput:
        if not input_data.smb_returns or not input_data.hml_returns:
            return EstimateFamaFrenchFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=_SMB_HML_UNAVAILABLE_REASON,
                observations_used=0,
            )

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
            return EstimateFamaFrenchFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
            )

        aligned_asset, aligned_market = ReturnSeriesService.align(
            asset_result.dates, asset_result.returns, market_result.dates, market_result.returns
        )

        if len(aligned_asset) < _MIN_ALIGNED_OBSERVATIONS:
            return EstimateFamaFrenchFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(aligned_asset)} overlapping trading date(s) between "
                    f"{input_data.asset_symbol} and {input_data.market_symbol} in the requested "
                    f"range -- at least {_MIN_ALIGNED_OBSERVATIONS} are required."
                ),
                observations_used=len(aligned_asset),
            )

        if len(aligned_asset) != len(input_data.smb_returns) or len(aligned_asset) != len(
            input_data.hml_returns
        ):
            return EstimateFamaFrenchFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"smb_returns/hml_returns length ({len(input_data.smb_returns)}/"
                    f"{len(input_data.hml_returns)}) does not match the {len(aligned_asset)} "
                    "aligned asset/market observation(s) -- SMB/HML must be supplied pre-aligned "
                    "to the same overlapping trading dates."
                ),
                observations_used=len(aligned_asset),
            )

        daily_risk_free = input_data.risk_free_rate / _TRADING_DAYS_PER_YEAR
        asset_excess_returns = [r - daily_risk_free for r in aligned_asset]
        market_excess_returns = [r - daily_risk_free for r in aligned_market]

        result = self._estimate_fama_french_use_case.execute(
            EstimateFamaFrenchInput(
                asset_excess_returns=asset_excess_returns,
                market_excess_returns=market_excess_returns,
                smb_returns=input_data.smb_returns,
                hml_returns=input_data.hml_returns,
            )
        )

        return EstimateFamaFrenchFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=len(aligned_asset),
        )
