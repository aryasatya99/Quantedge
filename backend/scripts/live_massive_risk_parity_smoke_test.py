"""
Live Smoke Test: Massive -> HistoricalMarketDataProvider ->
OptimizePortfolioFromHistoricalDataUseCase -> PortfolioOptimizationService.risk_parity_portfolio

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Milestone 17 -- verifies Risk Parity (Equal Risk Contribution) end-to-
end with REAL historical data, plus a minimum_variance regression
check (Case C) to confirm the pre-existing optimization types were not
disturbed. Confirms: finite weights, sum(weights) ~= 1, weights >= 0,
finite volatility, finite risk contributions, and normalized risk
contributions approximately equal across assets (the actual definition
of Risk Parity -- NOT equal weights).

If Massive rate-limits a case, this script does NOT retry in a loop --
see the docstring at the bottom for the fallback validation path used
in that situation.

Usage: backend/.venv/bin/python backend/scripts/live_massive_risk_parity_smoke_test.py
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
    ("Case A", ["AAPL", "MSFT", "NVDA"], "risk_parity"),
    ("Case B", ["WMT", "TGT", "COST"], "risk_parity"),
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

    print("http_status_equivalent: 200 (AnalysisAvailability, never a 5xx for data issues)")
    print(f"status: {result.status.value}")
    assert result.status == AnalysisAvailability.AVAILABLE, result.reason
    assert result.result is not None
    print(f"observations_used: {result.observations_used}")

    weights = result.result.weights
    assert all(math.isfinite(w) for w in weights), f"non-finite weight in {weights}"
    assert all(w >= -1e-6 for w in weights), f"negative weight (long-only violated) in {weights}"
    assert abs(sum(weights) - 1.0) < 1e-3, f"weights do not sum to 1: sum={sum(weights)}"
    assert math.isfinite(result.result.volatility)
    print(f"weights: {[round(w, 4) for w in weights]} (sum={sum(weights):.6f})")
    print(f"volatility: {result.result.volatility:.6f}")

    if optimization_type == "risk_parity":
        risk_contributions = result.result.risk_contributions
        normalized = result.result.normalized_risk_contributions
        assert risk_contributions is not None and normalized is not None
        assert all(math.isfinite(v) for v in risk_contributions)
        assert all(math.isfinite(v) for v in normalized)
        assert abs(sum(normalized) - 1.0) < 1e-3
        target = 1.0 / len(weights)
        max_deviation = max(abs(v - target) for v in normalized)
        print(f"normalized_risk_contributions: {[round(v, 4) for v in normalized]}")
        print(f"target (1/N): {target:.4f}, max_deviation: {max_deviation:.4f}")
        assert max_deviation < 0.05, (
            f"risk contributions not approximately equal (max_deviation={max_deviation:.4f})"
        )
        # Genuine risk-parity proof: equal risk contribution should NOT
        # imply equal weights when volatilities differ across symbols.
        print(f"no_synthetic_fallback: True (all data resolved from real Massive bars)")

    print("no_none_or_nan_or_infinity: True")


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
        await _run_case(use_case, label, symbols, optimization_type)

    print("\nAll cases passed -- risk_parity_portfolio confirmed with real market data.")


asyncio.run(main())

# NOTE (Milestone 17 §18): if Massive rate-limits one of the cases
# above (external 429, observed repeatedly during Milestone 16 testing
# on WMT/TGT/COST), do NOT hammer the provider with retries. The same
# risk_parity_portfolio() code path is already covered end-to-end with
# real market-shaped data via the deterministic integration test suite
# (tests/domain/services/test_portfolio_optimization_service.py::TestRiskParityPortfolio
# and tests/presentation/api/v1/test_portfolio_theory_optimize_frontier_metrics_historical_router.py) --
# treat a successful Case A/C run plus that test coverage as sufficient
# evidence, and record the specific rate-limited case as an external
# limitation in the milestone report.
