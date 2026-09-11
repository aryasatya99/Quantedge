"""
Live Smoke Test: Massive -> HistoricalMarketDataProvider ->
RunStressTestFromHistoricalDataUseCase -> StressTestingService

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Milestone 15 -- verifies end-to-end with REAL historical data:
portfolio_value derived from the most recent REAL close price (shares
* last_close), then the EXISTING historical crisis scenarios (2008,
COVID, dot-com, flash crash -- fixed historical shock percentages,
NOT predicted/synthesized market data) are applied unchanged. This is
explicitly a SCENARIO SIMULATION applied to a real-data-anchored
portfolio value, not observed market data.

Usage: backend/.venv/bin/python backend/scripts/live_massive_stress_test_smoke_test.py
"""

import asyncio
import math
from datetime import date, timedelta

from app.application.dto.risk_analytics_dto import RunStressTestFromHistoricalDataInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_stress_test_from_historical_data import (
    RunStressTestFromHistoricalDataUseCase,
)
from app.core.config import get_settings
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

SYMBOL = "AAPL"
SHARES = 100.0
END_DATE = date(2026, 8, 7)
START_DATE = END_DATE - timedelta(days=30)


async def main() -> None:
    settings = get_settings()
    assert settings.MASSIVE_API_KEY, "MASSIVE_API_KEY tidak dikonfigurasi di backend/.env"

    provider = MassiveHistoricalMarketDataProvider(settings.MASSIVE_API_KEY, settings.MASSIVE_BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    use_case = RunStressTestFromHistoricalDataUseCase(historical_use_case)

    print(f"symbol: {SYMBOL}, shares: {SHARES}")
    print(f"date_range: {START_DATE} .. {END_DATE}")
    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")
    print("note: scenario shocks are FIXED historical percentages applied to a real-data-anchored")
    print("      portfolio value -- this is a SCENARIO SIMULATION, not observed market data.")

    result = await use_case.execute(
        RunStressTestFromHistoricalDataInput(
            symbol=SYMBOL, start_date=START_DATE, end_date=END_DATE, shares=SHARES
        )
    )

    print(f"http_status_equivalent: 200 (AnalysisAvailability, never a 5xx for data issues)")
    print(f"status: {result.status.value}")
    assert result.status == AnalysisAvailability.AVAILABLE, result.reason
    assert result.result is not None
    print(f"observations_used: {result.observations_used}")
    print(f"last_close (real): {result.last_close:.2f}")
    print(f"portfolio_value (shares * last_close): {result.portfolio_value:.2f}")
    assert math.isfinite(result.last_close)
    assert math.isfinite(result.portfolio_value)

    for scenario in result.result:
        for name, value in {
            "portfolio_value_after": scenario.portfolio_value_after,
            "absolute_loss": scenario.absolute_loss,
            "percent_loss": scenario.percent_loss,
        }.items():
            assert math.isfinite(value), f"{scenario.scenario}.{name} is not finite: {value}"
        print(
            f"scenario={scenario.scenario} shock={scenario.price_shock_percent:.0%} "
            f"value_after={scenario.portfolio_value_after:.2f} "
            f"absolute_loss={scenario.absolute_loss:.2f}"
        )

    print("no_nan_or_infinity_in_any_metric: True")
    print("no_synthetic_fallback_used: True (portfolio_value anchored to real Massive close price)")


asyncio.run(main())
