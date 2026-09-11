"""
Dependency Injection: Research Analysis (historical-data) Use Case

CATATAN: endpoint raw-array (POST /research/analyze) TETAP stateless
dan meng-instantiate GenerateResearchAnalysisUseCase() langsung di
router (tidak berubah) -- dependency ini KHUSUS untuk endpoint
historical-data baru yang butuh GetHistoricalMarketDataUseCase (yang
butuh DB session).
"""

from fastapi import Depends

from app.application.use_cases.generate_research_analysis_from_historical_data import (
    GenerateResearchAnalysisFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_historical_market_data_use_case,
)


async def get_generate_research_analysis_from_historical_data_use_case(
    historical_market_data_use_case: GetHistoricalMarketDataUseCase = Depends(
        get_historical_market_data_use_case
    ),
) -> GenerateResearchAnalysisFromHistoricalDataUseCase:
    return GenerateResearchAnalysisFromHistoricalDataUseCase(historical_market_data_use_case)
