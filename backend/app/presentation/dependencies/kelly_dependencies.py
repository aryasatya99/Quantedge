"""
Dependency Injection: Kelly Criterion (historical-data) Use Case

CATATAN: endpoint raw-array (POST /kelly/calculate) TETAP stateless dan
meng-instantiate CalculateKellyUseCase() langsung di router (tidak
berubah) -- dependency ini KHUSUS untuk endpoint historical-data baru
yang butuh GetReturnSeriesUseCase (yang butuh DB session), pola yang
SAMA persis dengan portfolio_theory_dependencies.py (CAPM historical).
"""

from fastapi import Depends

from app.application.use_cases.calculate_kelly_from_historical_data import (
    CalculateKellyFromHistoricalDataUseCase,
)
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_return_series_use_case,
)


async def get_calculate_kelly_from_historical_data_use_case(
    return_series_use_case: GetReturnSeriesUseCase = Depends(get_return_series_use_case),
) -> CalculateKellyFromHistoricalDataUseCase:
    return CalculateKellyFromHistoricalDataUseCase(return_series_use_case)
