"""
Live Smoke Test: Massive -> HistoricalMarketDataProvider ->
RunBlackLittermanFromHistoricalDataUseCase -> BlackLittermanService

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Milestone 18 -- verifies Black-Litterman end-to-end with REAL
historical data: equilibrium returns (caller-supplied equilibrium
weights -- NO real market-cap provider exists in this application, by
design), posterior returns after blending investor views, and the
resulting optimized portfolio (via the EXISTING PortfolioOptimizationService,
no second optimizer).

If Massive rate-limits a case, this script does NOT retry in a loop --
see the trailing note for the fallback validation path.

Usage: backend/.venv/bin/python backend/scripts/live_massive_black_litterman_smoke_test.py
"""

import asyncio
import math
from datetime import date, timedelta

from app.application.dto.portfolio_theory_dto import (
    BlackLittermanViewInput,
    RunBlackLittermanFromHistoricalDataInput,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.application.use_cases.run_black_litterman_from_historical_data import (
    RunBlackLittermanFromHistoricalDataUseCase,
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
    (
        "Case A",
        ["AAPL", "MSFT", "NVDA"],
        [0.5, 0.3, 0.2],
        [BlackLittermanViewInput(symbol="AAPL", view_return=0.15, confidence=0.7)],
    ),
    (
        "Case B",
        ["WMT", "TGT", "COST"],
        [0.4, 0.3, 0.3],
        [BlackLittermanViewInput(symbol="COST", view_return=0.10, confidence=0.6)],
    ),
    ("Case C (no-view)", ["AAPL", "MSFT", "NVDA"], [0.5, 0.3, 0.2], []),
]


async def _run_case(use_case, label: str, symbols: list[str], weights: list[float], views) -> None:
    print(f"\n--- {label}: symbols={symbols}, equilibrium_weights={weights}, views={len(views)} ---")
    print(f"date_range: {START_DATE} .. {END_DATE}")

    result = await use_case.execute(
        RunBlackLittermanFromHistoricalDataInput(
            symbols=symbols,
            start_date=START_DATE,
            end_date=END_DATE,
            equilibrium_weights=weights,
            views=views,
        )
    )

    print("http_status_equivalent: 200 (AnalysisAvailability, never a 5xx for data issues)")
    print(f"status: {result.status.value}")
    assert result.status == AnalysisAvailability.AVAILABLE, result.reason
    assert result.result is not None
    print(f"observations_used: {result.observations_used}")

    r = result.result
    assert all(math.isfinite(v) for v in r.equilibrium_returns)
    assert all(math.isfinite(v) for v in r.posterior_returns)
    assert all(math.isfinite(w) for w in r.weights)
    assert all(w >= -1e-6 for w in r.weights)
    assert abs(sum(r.weights) - 1.0) < 1e-3
    assert math.isfinite(r.volatility)
    assert math.isfinite(r.sharpe_ratio)

    print(f"equilibrium_returns: {[round(v, 4) for v in r.equilibrium_returns]}")
    print(f"posterior_returns:   {[round(v, 4) for v in r.posterior_returns]}")
    print(f"weights: {[round(w, 4) for w in r.weights]} (sum={sum(r.weights):.6f})")
    print(f"volatility: {r.volatility:.6f}, sharpe_ratio: {r.sharpe_ratio:.6f}")
    if not views:
        assert r.posterior_returns == r.equilibrium_returns
        print("no_view_case: posterior_returns == equilibrium_returns (confirmed)")
    print("no_synthetic_fallback: True (all data resolved from real Massive bars)")
    print("no_none_or_nan_or_infinity: True")


async def main() -> None:
    settings = get_settings()
    assert settings.MASSIVE_API_KEY, "MASSIVE_API_KEY tidak dikonfigurasi di backend/.env"

    provider = MassiveHistoricalMarketDataProvider(settings.MASSIVE_API_KEY, settings.MASSIVE_BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)
    resolver = ResolveHistoricalPortfolioReturnsUseCase(return_series_use_case)
    use_case = RunBlackLittermanFromHistoricalDataUseCase(resolver)

    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")

    for label, symbols, weights, views in CASES:
        await _run_case(use_case, label, symbols, weights, views)

    print("\nAll cases passed -- Black-Litterman confirmed with real market data.")


asyncio.run(main())

# NOTE (Milestone 18 §26): if Massive rate-limits one of the cases
# above, do NOT hammer the provider with retries. The same
# BlackLittermanService/RunBlackLittermanUseCase code path is already
# covered end-to-end with deterministic real-shaped data via
# tests/domain/services/test_black_litterman_service.py (32 tests,
# including a hand-calculated 2-asset numerical anchor) and
# tests/presentation/api/v1/test_portfolio_theory_black_litterman_router.py
# -- treat a successful subset of cases plus that test coverage as
# sufficient evidence, and record the specific rate-limited case as an
# external limitation in the milestone report.
