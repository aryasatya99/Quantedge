"""
Use Case: CalculateKellyFromHistoricalDataUseCase

Titik integrasi Kelly Criterion <-> Historical Market Data infra. TIDAK
ADA formula Kelly baru di sini -- use case ini HANYA: (1) mengambil
deret return riil lewat GetReturnSeriesUseCase yang SUDAH ADA (reuse
penuh), (2) menurunkan expected_return/variance PER-PERIODE (mean/
variance return apa adanya, TIDAK diannualisasi -- KellyCriterionService.
continuous_kelly tidak punya konvensi periode waktu eksplisit, jadi
statistik sesuai granularitas data historis dipakai langsung), lalu
(3) memanggil CalculateKellyUseCase yang SUDAH ADA mode="continuous"
apa adanya -- rumus f*=mu/sigma^2 SAMA PERSIS dengan endpoint raw-array.

HANYA mode continuous yang didukung dari data historis -- mode binary
(win_probability/win_loss_ratio) adalah statistik taruhan diskrit yang
TIDAK bisa diturunkan dari deret return kontinu tanpa mengarang ambang
batas win/lose yang tidak ada di formula aslinya.

Kegagalan resolusi historis ATAU variance historis <= 0 (KellyCriterionService.
continuous_kelly melempar ValueError untuk kasus ini) TIDAK melempar
exception ke caller -- dikembalikan sebagai status UNAVAILABLE + reason,
konsisten dengan pola CAPM/Factor Model/Fama-French historical-data
use case. TIDAK PERNAH mengarang win_probability/win_loss_ratio.
"""

import numpy as np

from app.application.dto.historical_market_data_dto import GetReturnSeriesInput
from app.application.dto.kelly_dto import (
    CalculateKellyFromHistoricalDataInput,
    CalculateKellyFromHistoricalDataOutput,
    CalculateKellyInput,
)
from app.application.use_cases.calculate_kelly import CalculateKellyUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.value_objects.analysis_availability import AnalysisAvailability

# Sama dengan _MIN_ALIGNED_OBSERVATIONS yang sudah dipakai
# AnalyzeCapmFromHistoricalDataUseCase.
_MIN_OBSERVATIONS = 2


class CalculateKellyFromHistoricalDataUseCase:
    """Use case untuk menghitung Kelly Criterion (continuous) dari symbol + rentang tanggal."""

    def __init__(self, get_return_series_use_case: GetReturnSeriesUseCase) -> None:
        self._get_return_series_use_case = get_return_series_use_case

    async def execute(
        self, input_data: CalculateKellyFromHistoricalDataInput
    ) -> CalculateKellyFromHistoricalDataOutput:
        try:
            return_series = await self._get_return_series_use_case.execute(
                GetReturnSeriesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError as exc:
            return CalculateKellyFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
                expected_return=None,
                variance=None,
            )

        if len(return_series.returns) < _MIN_OBSERVATIONS:
            return CalculateKellyFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(return_series.returns)} historical return observation(s) "
                    f"available for {input_data.symbol} in the requested range -- at least "
                    f"{_MIN_OBSERVATIONS} are required for Kelly Criterion."
                ),
                observations_used=len(return_series.returns),
                expected_return=None,
                variance=None,
            )

        returns_array = np.array(return_series.returns)
        expected_return = float(np.mean(returns_array))
        variance = float(np.var(returns_array, ddof=1))

        try:
            kelly_output = CalculateKellyUseCase().execute(
                CalculateKellyInput(
                    mode="continuous",
                    expected_return=expected_return,
                    variance=variance,
                )
            )
        except ValueError as exc:
            return CalculateKellyFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=len(return_series.returns),
                expected_return=expected_return,
                variance=variance,
            )

        return CalculateKellyFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=kelly_output,
            reason=None,
            observations_used=len(return_series.returns),
            expected_return=expected_return,
            variance=variance,
        )
