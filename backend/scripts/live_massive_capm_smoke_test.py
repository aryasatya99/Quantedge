"""
Live Smoke Test: Massive -> HistoricalMarketDataProvider ->
GetReturnSeriesUseCase -> AnalyzeCapmFromHistoricalDataUseCase -> CAPMService

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Usage: backend/.venv/bin/python backend/scripts/live_massive_capm_smoke_test.py
"""

import asyncio
from datetime import date, timedelta

from app.application.dto.portfolio_theory_dto import AnalyzeCapmFromHistoricalDataInput
from app.application.use_cases.analyze_capm_from_historical_data import (
    AnalyzeCapmFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.core.config import get_settings
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

ASSET_SYMBOL = "AAPL"
MARKET_SYMBOL = "SPY"
END_DATE = date(2026, 8, 7)
START_DATE = END_DATE - timedelta(days=90)
RISK_FREE_RATE = 0.02


async def main() -> None:
    settings = get_settings()
    assert settings.MASSIVE_API_KEY, "MASSIVE_API_KEY tidak dikonfigurasi di backend/.env"

    provider = MassiveHistoricalMarketDataProvider(settings.MASSIVE_API_KEY, settings.MASSIVE_BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)
    capm_use_case = AnalyzeCapmFromHistoricalDataUseCase(return_series_use_case)

    result = await capm_use_case.execute(
        AnalyzeCapmFromHistoricalDataInput(
            asset_symbol=ASSET_SYMBOL,
            market_symbol=MARKET_SYMBOL,
            start_date=START_DATE,
            end_date=END_DATE,
            risk_free_rate=RISK_FREE_RATE,
        )
    )

    print(f"symbol: {ASSET_SYMBOL} (market benchmark: {MARKET_SYMBOL})")
    print(f"requested_date_range: {START_DATE} .. {END_DATE}")
    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")
    print(f"status: {result.status.value}")
    print(f"observations_used: {result.observations_used}")

    if result.status != AnalysisAvailability.AVAILABLE:
        print(f"reason: {result.reason}")
        return

    bars = repository._storage  # noqa: SLF001 -- smoke-test-only introspection
    for symbol in (ASSET_SYMBOL, MARKET_SYMBOL):
        dates = sorted(d for (sym, d, _interval) in bars.keys() if sym == symbol)
        if dates:
            print(f"actual_returned_date_range[{symbol}]: {dates[0]} .. {dates[-1]} ({len(dates)} bars)")

    output = result.result
    print(f"beta: {output.beta:.6f}")
    print(f"alpha: {output.alpha:.6f}")
    print(f"expected_return: {output.expected_return:.6f}")
    print(f"risk_free_rate_input: {RISK_FREE_RATE}")


asyncio.run(main())
