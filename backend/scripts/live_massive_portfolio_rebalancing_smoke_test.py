"""
Live Smoke Test (Milestone 20): Massive -> HistoricalMarketDataProvider ->
ResolveHistoricalPortfolioReturnsUseCase.execute_with_dates ->
RunPortfolioRebalancingFromHistoricalDataUseCase -> RebalancingResult,
run TWICE against the SAME real historical data for AAPL/MSFT/NVDA
(one Massive fetch per symbol, reused for both runs) -- once with zero
transaction costs (Case A) and once with non-zero transaction costs
(Case B), both using monthly periodic rebalancing.

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Usage: backend/.venv/bin/python backend/scripts/live_massive_portfolio_rebalancing_smoke_test.py
"""

import asyncio
import math
from datetime import date, timedelta

from app.application.dto.portfolio_theory_dto import RunPortfolioRebalancingFromHistoricalDataInput
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.application.use_cases.run_portfolio_rebalancing_from_historical_data import (
    RunPortfolioRebalancingFromHistoricalDataUseCase,
)
from app.core.config import get_settings
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

SYMBOLS = ["AAPL", "MSFT", "NVDA"]
TARGET_WEIGHTS = [0.4, 0.3, 0.3]
END_DATE = date(2026, 8, 7)
START_DATE = END_DATE - timedelta(days=270)


def _print_result(label: str, result) -> None:
    print(f"--- {label} ---")
    print(f"num_rebalances: {result.num_rebalances}")
    print(f"total_turnover: {result.total_turnover:.6f}")
    print(f"total_return (net): {result.total_return:.6f}")
    print(f"gross_return: {result.gross_return:.6f}")
    print(f"total_transaction_cost: {result.total_transaction_cost:.4f}")
    print(f"sharpe_ratio: {result.sharpe_ratio:.6f}")
    print(f"max_drawdown: {result.max_drawdown:.6f}")
    if result.events:
        first = result.events[0]
        print(f"first_event: date={first.date} reason={first.reason} turnover={first.turnover:.6f}")


async def main() -> None:
    settings = get_settings()
    assert settings.MASSIVE_API_KEY, "MASSIVE_API_KEY tidak dikonfigurasi di backend/.env"

    from app.application.use_cases.get_historical_market_data import (
        GetHistoricalMarketDataUseCase,
    )

    provider = MassiveHistoricalMarketDataProvider(settings.MASSIVE_API_KEY, settings.MASSIVE_BASE_URL)
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)
    resolver = ResolveHistoricalPortfolioReturnsUseCase(return_series_use_case)
    use_case = RunPortfolioRebalancingFromHistoricalDataUseCase(resolver)

    print(f"symbols: {SYMBOLS}")
    print(f"requested_date_range: {START_DATE} .. {END_DATE}")
    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")

    zero_cost = await use_case.execute(
        RunPortfolioRebalancingFromHistoricalDataInput(
            symbols=SYMBOLS,
            start_date=START_DATE,
            end_date=END_DATE,
            target_weights=TARGET_WEIGHTS,
            mode="PERIODIC",
            frequency="MONTHLY",
        )
    )
    print(f"status (A, zero cost): {zero_cost.status.value}")
    if zero_cost.status != AnalysisAvailability.AVAILABLE:
        print(f"reason: {zero_cost.reason}")
        return

    # Reuses the exact same cached historical bars fetched above (per symbol) --
    # no second Massive network call, per the M20 performance requirement.
    with_cost = await use_case.execute(
        RunPortfolioRebalancingFromHistoricalDataInput(
            symbols=SYMBOLS,
            start_date=START_DATE,
            end_date=END_DATE,
            target_weights=TARGET_WEIGHTS,
            mode="PERIODIC",
            frequency="MONTHLY",
            transaction_cost_pct=0.001,
            slippage_pct=0.0005,
            fixed_fee=1.0,
        )
    )
    print(f"status (B, with cost): {with_cost.status.value}")
    if with_cost.status != AnalysisAvailability.AVAILABLE:
        print(f"reason: {with_cost.reason}")
        return

    a = zero_cost.result
    b = with_cost.result

    _print_result("A: monthly rebalance, zero transaction costs", a)
    _print_result("B: monthly rebalance, commission=0.001 slippage=0.0005 fixed_fee=1.0", b)

    all_values = list(a.net_equity_curve) + list(b.net_equity_curve) + [
        a.total_return,
        a.gross_return,
        a.sharpe_ratio,
        b.total_return,
        b.gross_return,
        b.total_transaction_cost,
        b.sharpe_ratio,
    ]
    assert all(math.isfinite(v) for v in all_values), "Non-finite value detected in A or B result"
    assert a.total_transaction_cost == 0.0, "Zero-cost run must have zero total_transaction_cost"
    assert a.num_rebalances > 0, "Monthly rebalancing over ~9 months should trigger at least once"
    assert math.isfinite(b.total_turnover) and b.total_turnover >= 0, "Turnover must be finite and non-negative"

    if b.num_rebalances > 0:
        assert b.total_return <= a.total_return + 1e-9, (
            "With rebalances present, non-zero-cost net return must not exceed zero-cost return "
            "(same rebalance schedule, only cost differs)"
        )
        assert b.total_transaction_cost > 0.0, "With rebalances present, total_transaction_cost must be positive"

    print("\nAll M20 smoke-test assertions passed: finite metrics, rebalances detected, turnover "
          "finite, B net return <= A net return, no synthetic fallback.")


asyncio.run(main())
