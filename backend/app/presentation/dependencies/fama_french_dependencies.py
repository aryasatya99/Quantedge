"""
Dependency Injection: Fama-French (historical-data) Use Cases

CATATAN: endpoint Fama-French raw-array (POST /fama-french/estimate,
POST /fama-french/five-factor/estimate) TETAP stateless (tidak
berubah) -- dependency ini KHUSUS untuk endpoint historical-data yang
butuh GetReturnSeriesUseCase (yang butuh DB session).
"""

from fastapi import Depends

from app.application.use_cases.estimate_fama_french_five_factor_from_historical_data import (
    EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase,
)
from app.application.use_cases.estimate_fama_french_from_historical_data import (
    EstimateFamaFrenchFromHistoricalDataUseCase,
)
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_return_series_use_case,
)


async def get_estimate_fama_french_from_historical_data_use_case(
    return_series_use_case: GetReturnSeriesUseCase = Depends(get_return_series_use_case),
) -> EstimateFamaFrenchFromHistoricalDataUseCase:
    return EstimateFamaFrenchFromHistoricalDataUseCase(return_series_use_case)


async def get_estimate_fama_french_five_factor_from_historical_data_use_case(
    return_series_use_case: GetReturnSeriesUseCase = Depends(get_return_series_use_case),
) -> EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase:
    return EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase(return_series_use_case)
