"""
Use Case: EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase

Titik integrasi Fama-French 5-Factor <-> Historical Market Data infra --
SAMA PERSIS pola EstimateFamaFrenchFromHistoricalDataUseCase (FF3),
TERBATAS pada market_excess_returns & asset_excess_returns saja. SMB,
HML, RMW, dan CMA TIDAK PERNAH diresolusi otomatis di sini -- aplikasi
ini tidak punya sumber data untuk itu (dataset lintas-saham size/
value/profitability/investment dari Ken French Data Library, yang
tidak terintegrasi sama sekali). Kalau caller tidak menyuplai keempat
deret itu secara langsung, hasil SELALU UNAVAILABLE -- tidak pernah
dikarang.

Konversi return -> EXCESS return memakai pendekatan standar yang SAMA
dipakai FF3 (daily_risk_free = annual_risk_free_rate / 252, excess =
return - daily_risk_free) -- ini rumus, bukan data yang dikarang.

TIDAK ada kalkulasi Fama-French baru di sini -- setelah excess return
diresolusi, use case ini memanggil EstimateFamaFrenchFiveFactorUseCase
yang SUDAH ADA (yang memanggil FamaFrenchFiveFactorService ->
FactorRegressionService) apa adanya.
"""

from app.application.dto.fama_french_dto import (
    EstimateFamaFrenchFiveFactorFromHistoricalDataInput,
    EstimateFamaFrenchFiveFactorFromHistoricalDataOutput,
    EstimateFamaFrenchFiveFactorInput,
)
from app.application.dto.historical_market_data_dto import GetReturnSeriesInput
from app.application.use_cases.estimate_fama_french_five_factor import (
    EstimateFamaFrenchFiveFactorUseCase,
)
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.services.return_series_service import ReturnSeriesService
from app.domain.value_objects.analysis_availability import AnalysisAvailability

_MIN_ALIGNED_OBSERVATIONS = 2
_TRADING_DAYS_PER_YEAR = 252

_FACTORS_UNAVAILABLE_REASON = (
    "SMB, HML, RMW, and CMA factor return datasets are not available -- this application "
    "has no integration with the Ken French Data Library or any equivalent cross-sectional "
    "factor dataset. Supply smb_returns, hml_returns, rmw_returns, and cma_returns directly "
    "if you have your own source; they cannot be resolved automatically."
)


class EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase:
    """Use case untuk menjalankan Fama-French 5-Factor dari symbol + rentang tanggal (market/asset saja)."""

    def __init__(
        self,
        get_return_series_use_case: GetReturnSeriesUseCase,
        estimate_fama_french_five_factor_use_case: EstimateFamaFrenchFiveFactorUseCase | None = None,
    ) -> None:
        self._get_return_series_use_case = get_return_series_use_case
        self._estimate_fama_french_five_factor_use_case = (
            estimate_fama_french_five_factor_use_case or EstimateFamaFrenchFiveFactorUseCase()
        )

    async def execute(
        self, input_data: EstimateFamaFrenchFiveFactorFromHistoricalDataInput
    ) -> EstimateFamaFrenchFiveFactorFromHistoricalDataOutput:
        if not (
            input_data.smb_returns
            and input_data.hml_returns
            and input_data.rmw_returns
            and input_data.cma_returns
        ):
            return EstimateFamaFrenchFiveFactorFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=_FACTORS_UNAVAILABLE_REASON,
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
            return EstimateFamaFrenchFiveFactorFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
            )

        aligned_asset, aligned_market = ReturnSeriesService.align(
            asset_result.dates, asset_result.returns, market_result.dates, market_result.returns
        )

        if len(aligned_asset) < _MIN_ALIGNED_OBSERVATIONS:
            return EstimateFamaFrenchFiveFactorFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(aligned_asset)} overlapping trading date(s) between "
                    f"{input_data.asset_symbol} and {input_data.market_symbol} in the requested "
                    f"range -- at least {_MIN_ALIGNED_OBSERVATIONS} are required."
                ),
                observations_used=len(aligned_asset),
            )

        factor_series = {
            "smb_returns": input_data.smb_returns,
            "hml_returns": input_data.hml_returns,
            "rmw_returns": input_data.rmw_returns,
            "cma_returns": input_data.cma_returns,
        }
        mismatched = {
            name: len(series)
            for name, series in factor_series.items()
            if len(series) != len(aligned_asset)
        }
        if mismatched:
            return EstimateFamaFrenchFiveFactorFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Factor return length(s) {mismatched} do not match the "
                    f"{len(aligned_asset)} aligned asset/market observation(s) -- all factor "
                    "series must be supplied pre-aligned to the same overlapping trading dates."
                ),
                observations_used=len(aligned_asset),
            )

        daily_risk_free = input_data.risk_free_rate / _TRADING_DAYS_PER_YEAR
        asset_excess_returns = [r - daily_risk_free for r in aligned_asset]
        market_excess_returns = [r - daily_risk_free for r in aligned_market]

        result = self._estimate_fama_french_five_factor_use_case.execute(
            EstimateFamaFrenchFiveFactorInput(
                asset_excess_returns=asset_excess_returns,
                market_excess_returns=market_excess_returns,
                smb_returns=input_data.smb_returns,
                hml_returns=input_data.hml_returns,
                rmw_returns=input_data.rmw_returns,
                cma_returns=input_data.cma_returns,
            )
        )

        return EstimateFamaFrenchFiveFactorFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=len(aligned_asset),
        )
