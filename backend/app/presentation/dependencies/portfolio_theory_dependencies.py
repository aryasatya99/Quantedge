"""
Dependency Injection: Portfolio Theory (CAPM historical-data) Use Cases

CATATAN: endpoint CAPM raw-array (POST /portfolio-theory/capm) TETAP
stateless dan meng-instantiate AnalyzeCapmUseCase() langsung di router
(tidak berubah) -- dependency ini KHUSUS untuk endpoint historical-data
baru yang butuh GetReturnSeriesUseCase (yang butuh DB session).
"""

from fastapi import Depends

from app.application.use_cases.analyze_capm_from_historical_data import (
    AnalyzeCapmFromHistoricalDataUseCase,
)
from app.application.use_cases.analyze_portfolio_metrics_from_historical_data import (
    AnalyzePortfolioMetricsFromHistoricalDataUseCase,
)
from app.application.use_cases.get_efficient_frontier_from_historical_data import (
    GetEfficientFrontierFromHistoricalDataUseCase,
)
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.optimize_portfolio_from_historical_data import (
    OptimizePortfolioFromHistoricalDataUseCase,
)
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.application.use_cases.run_black_litterman_from_historical_data import (
    RunBlackLittermanFromHistoricalDataUseCase,
)
from app.application.use_cases.run_portfolio_rebalancing_from_historical_data import (
    RunPortfolioRebalancingFromHistoricalDataUseCase,
)
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_return_series_use_case,
)


async def get_analyze_capm_from_historical_data_use_case(
    return_series_use_case: GetReturnSeriesUseCase = Depends(get_return_series_use_case),
) -> AnalyzeCapmFromHistoricalDataUseCase:
    return AnalyzeCapmFromHistoricalDataUseCase(return_series_use_case)


async def get_resolve_historical_portfolio_returns_use_case(
    return_series_use_case: GetReturnSeriesUseCase = Depends(get_return_series_use_case),
) -> ResolveHistoricalPortfolioReturnsUseCase:
    return ResolveHistoricalPortfolioReturnsUseCase(return_series_use_case)


async def get_optimize_portfolio_from_historical_data_use_case(
    resolve_historical_portfolio_returns_use_case: ResolveHistoricalPortfolioReturnsUseCase = Depends(
        get_resolve_historical_portfolio_returns_use_case
    ),
) -> OptimizePortfolioFromHistoricalDataUseCase:
    return OptimizePortfolioFromHistoricalDataUseCase(resolve_historical_portfolio_returns_use_case)


async def get_efficient_frontier_from_historical_data_use_case(
    resolve_historical_portfolio_returns_use_case: ResolveHistoricalPortfolioReturnsUseCase = Depends(
        get_resolve_historical_portfolio_returns_use_case
    ),
) -> GetEfficientFrontierFromHistoricalDataUseCase:
    return GetEfficientFrontierFromHistoricalDataUseCase(
        resolve_historical_portfolio_returns_use_case
    )


async def get_analyze_portfolio_metrics_from_historical_data_use_case(
    resolve_historical_portfolio_returns_use_case: ResolveHistoricalPortfolioReturnsUseCase = Depends(
        get_resolve_historical_portfolio_returns_use_case
    ),
) -> AnalyzePortfolioMetricsFromHistoricalDataUseCase:
    return AnalyzePortfolioMetricsFromHistoricalDataUseCase(
        resolve_historical_portfolio_returns_use_case
    )


async def get_run_black_litterman_from_historical_data_use_case(
    resolve_historical_portfolio_returns_use_case: ResolveHistoricalPortfolioReturnsUseCase = Depends(
        get_resolve_historical_portfolio_returns_use_case
    ),
) -> RunBlackLittermanFromHistoricalDataUseCase:
    return RunBlackLittermanFromHistoricalDataUseCase(resolve_historical_portfolio_returns_use_case)


async def get_run_portfolio_rebalancing_from_historical_data_use_case(
    resolve_historical_portfolio_returns_use_case: ResolveHistoricalPortfolioReturnsUseCase = Depends(
        get_resolve_historical_portfolio_returns_use_case
    ),
) -> RunPortfolioRebalancingFromHistoricalDataUseCase:
    return RunPortfolioRebalancingFromHistoricalDataUseCase(
        resolve_historical_portfolio_returns_use_case
    )
