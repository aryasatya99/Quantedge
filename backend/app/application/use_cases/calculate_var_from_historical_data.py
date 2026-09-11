"""
Use Case: CalculateVarFromHistoricalDataUseCase

Titik integrasi VaR <-> Historical Market Data infra. TIDAK ADA
kalkulasi VaR baru di sini -- use case ini HANYA: (1) mengambil deret
return riil lewat GetReturnSeriesUseCase yang SUDAH ADA (reuse penuh,
infra yang sama dipakai CAPM/Factor Model/Fama-French/Backtesting --
provider/cache/request-coalescing TIDAK PERNAH di-bypass), lalu
(2) memanggil CalculateVarUseCase yang SUDAH ADA (yang memanggil
RiskAnalyticsService yang sudah ada) apa adanya -- rumus historical/
parametric/conditional VaR, konvensi tanda, dan makna confidence_level
SAMA PERSIS dengan endpoint raw-array POST /risk/var.

Kegagalan resolusi historis (mis. Massive rate limit/auth/network,
symbol tidak valid, observasi tidak cukup) TIDAK melempar exception ke
caller -- dikembalikan sebagai status UNAVAILABLE + reason yang jelas,
konsisten dengan pola CAPM/Factor Model/Fama-French historical-data
use case. TIDAK PERNAH mengarang/interpolasi return yang hilang.
"""

from app.application.dto.historical_market_data_dto import GetReturnSeriesInput
from app.application.dto.risk_analytics_dto import (
    CalculateVarFromHistoricalDataInput,
    CalculateVarFromHistoricalDataOutput,
    CalculateVarInput,
)
from app.application.use_cases.calculate_var import CalculateVarUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.value_objects.analysis_availability import AnalysisAvailability

# Sama dengan _MIN_ALIGNED_OBSERVATIONS yang sudah dipakai
# AnalyzeCapmFromHistoricalDataUseCase -- ambang minimum sample size yang
# SUDAH established di codebase ini, bukan threshold baru yang dikarang.
_MIN_OBSERVATIONS = 2


class CalculateVarFromHistoricalDataUseCase:
    """Use case untuk menghitung VaR dari symbol + rentang tanggal (bukan array return mentah)."""

    def __init__(self, get_return_series_use_case: GetReturnSeriesUseCase) -> None:
        self._get_return_series_use_case = get_return_series_use_case

    async def execute(
        self, input_data: CalculateVarFromHistoricalDataInput
    ) -> CalculateVarFromHistoricalDataOutput:
        try:
            return_series = await self._get_return_series_use_case.execute(
                GetReturnSeriesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError as exc:
            return CalculateVarFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
            )

        if len(return_series.returns) < _MIN_OBSERVATIONS:
            return CalculateVarFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(return_series.returns)} historical return observation(s) "
                    f"available for {input_data.symbol} in the requested range -- at least "
                    f"{_MIN_OBSERVATIONS} are required for VaR."
                ),
                observations_used=len(return_series.returns),
            )

        var_output = CalculateVarUseCase().execute(
            CalculateVarInput(
                returns=return_series.returns,
                confidence_level=input_data.confidence_level,
            )
        )

        return CalculateVarFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=var_output,
            reason=None,
            observations_used=len(return_series.returns),
        )
