"""
Live Smoke Test: Massive -> HistoricalMarketDataProvider ->
OptimizePortfolioFromHistoricalDataUseCase -> PortfolioOptimizationService

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Milestone 16 -- verifies the maximum_sharpe_portfolio TypeError fix
end-to-end with REAL historical data across multiple real portfolios,
plus a minimum_variance regression check. Confirms: finite weights,
sum(weights) ~= 1, weights >= 0, finite expected_return/volatility/
sharpe_ratio, and -- most importantly -- NO NoneType/TypeError.

Usage: backend/.venv/bin/python backend/scripts/live_massive_portfolio_optimization_smoke_test.py
"""

import asyncio
import math
from datetime import date, timedelta

from app.application.dto.portfolio_theory_dto import OptimizePortfolioFromHistoricalDataInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.optimize_portfolio_from_historical_data import (
    OptimizePortfolioFromHistoricalDataUseCase,
)
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.core.config import get_settings
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

END_DATE = date(2026, 8, 7)
START_DATE = END_DATE - timedelta(days=270)

CASES = [
    ("Case A", ["AAPL", "MSFT", "NVDA"], "max_sharpe"),
    ("Case B", ["WMT", "TGT", "COST"], "max_sharpe"),
    ("Case C", ["AAPL", "MSFT", "NVDA"], "min_variance"),
]


async def _run_case(use_case, label: str, symbols: list[str], optimization_type: str) -> None:
    print(f"\n--- {label}: symbols={symbols}, optimization_type={optimization_type} ---")
    print(f"date_range: {START_DATE} .. {END_DATE}")

    result = await use_case.execute(
        OptimizePortfolioFromHistoricalDataInput(
            symbols=symbols,
            start_date=START_DATE,
            end_date=END_DATE,
            optimization_type=optimization_type,
        )
    )

    print(f"http_status_equivalent: 200 (AnalysisAvailability, never a 5xx for data issues)")
    print(f"status: {result.status.value}")
    assert result.status == AnalysisAvailability.AVAILABLE, result.reason
    assert result.result is not None
    print(f"observations_used: {result.observations_used}")

    weights = result.result.weights
    assert all(math.isfinite(w) for w in weights), f"non-finite weight in {weights}"
    assert all(w >= -1e-6 for w in weights), f"negative weight (long-only violated) in {weights}"
    assert abs(sum(weights) - 1.0) < 1e-3, f"weights do not sum to 1: sum={sum(weights)}"
    assert math.isfinite(result.result.expected_return)
    assert math.isfinite(result.result.volatility)
    assert math.isfinite(result.result.sharpe_ratio)

    print(f"weights: {[round(w, 4) for w in weights]} (sum={sum(weights):.6f})")
    print(f"expected_return: {result.result.expected_return:.6f}")
    print(f"volatility: {result.result.volatility:.6f}")
    print(f"sharpe_ratio: {result.result.sharpe_ratio:.6f}")
    print("no_none_type_error: True")


async def main() -> None:
    settings = get_settings()
    assert settings.MASSIVE_API_KEY, "MASSIVE_API_KEY tidak dikonfigurasi di backend/.env"

    provider = MassiveHistoricalMarketDataProvider(settings.MASSIVE_API_KEY, settings.MASSIVE_BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)
    resolver = ResolveHistoricalPortfolioReturnsUseCase(return_series_use_case)
    use_case = OptimizePortfolioFromHistoricalDataUseCase(resolver)

    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")

    for label, symbols, optimization_type in CASES:
        try:
            await _run_case(use_case, label, symbols, optimization_type)
        except TypeError as exc:
            print(f"\n!!! {label} REGRESSED -- TypeError still occurs: {exc}")
            raise

    print("\nAll cases passed -- maximum_sharpe_portfolio fix confirmed with real market data.")


asyncio.run(main())
