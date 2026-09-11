"""
Dependency Injection: Risk Analytics (VaR/Monte Carlo historical-data) Use Cases

CATATAN: endpoint raw-array (POST /risk/var, POST /risk/monte-carlo,
GET /risk/stress-test) TETAP stateless dan meng-instantiate use case-nya
langsung di router (tidak berubah) -- dependency ini KHUSUS untuk
endpoint historical-data baru yang butuh GetReturnSeriesUseCase/
GetHistoricalMarketDataUseCase (yang butuh DB session), pola yang SAMA
persis dengan portfolio_theory_dependencies.py (CAPM historical).
"""

from fastapi import Depends

from app.application.use_cases.calculate_var_from_historical_data import (
    CalculateVarFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.run_monte_carlo_from_historical_data import (
    RunMonteCarloFromHistoricalDataUseCase,
)
from app.application.use_cases.run_stress_test_from_historical_data import (
    RunStressTestFromHistoricalDataUseCase,
)
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_historical_market_data_use_case,
    get_return_series_use_case,
)


async def get_calculate_var_from_historical_data_use_case(
    return_series_use_case: GetReturnSeriesUseCase = Depends(get_return_series_use_case),
) -> CalculateVarFromHistoricalDataUseCase:
    return CalculateVarFromHistoricalDataUseCase(return_series_use_case)


async def get_run_monte_carlo_from_historical_data_use_case(
    return_series_use_case: GetReturnSeriesUseCase = Depends(get_return_series_use_case),
    historical_market_data_use_case: GetHistoricalMarketDataUseCase = Depends(
        get_historical_market_data_use_case
    ),
) -> RunMonteCarloFromHistoricalDataUseCase:
    return RunMonteCarloFromHistoricalDataUseCase(
        return_series_use_case, historical_market_data_use_case
    )


async def get_run_stress_test_from_historical_data_use_case(
    historical_market_data_use_case: GetHistoricalMarketDataUseCase = Depends(
        get_historical_market_data_use_case
    ),
) -> RunStressTestFromHistoricalDataUseCase:
    return RunStressTestFromHistoricalDataUseCase(historical_market_data_use_case)
