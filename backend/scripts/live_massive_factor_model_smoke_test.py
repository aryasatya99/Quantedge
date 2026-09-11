"""
Live Smoke Test: Massive -> HistoricalMarketDataProvider ->
GetReturnSeriesUseCase -> AnalyzeFactorModelUseCase -> FactorModelService

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Factor proxies: the Generic Factor Model (unlike Fama-French) accepts
ANY real symbol as a factor's return-series proxy via `benchmark_symbols`
(see AnalyzeFactorModelInput docstring) -- it does not require the
Ken French Data Library. This script uses SPY/IWM/IVE as real, publicly
tradable ETF proxies for MARKET/SIZE/VALUE, resolved via real Massive
data -- not fabricated factor data.

Portfolio holdings are left empty (no holdings -> portfolio_value=0);
this script verifies factor EXPOSURE resolution, not portfolio
valuation, so no synthetic holdings/quotes are needed.

Usage: backend/.venv/bin/python backend/scripts/live_massive_factor_model_smoke_test.py
"""

import asyncio
import uuid
from datetime import date, timedelta

from app.application.dto.factor_model_dto import AnalyzeFactorModelInput
from app.application.use_cases.analyze_factor_model import AnalyzeFactorModelUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.core.config import get_settings
from app.domain.entities.factor_model import FactorId, FactorStatus
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_holding_repository import FakeHoldingRepository
from tests.fakes.fake_market_data_repository import FakeMarketDataRepository

ASSET_SYMBOL = "AAPL"
END_DATE = date(2026, 8, 7)
START_DATE = END_DATE - timedelta(days=90)
BENCHMARK_SYMBOLS = {
    FactorId.MARKET: "SPY",
    FactorId.SIZE: "IWM",
    FactorId.VALUE: "IVE",
}


async def main() -> None:
    settings = get_settings()
    assert settings.MASSIVE_API_KEY, "MASSIVE_API_KEY tidak dikonfigurasi di backend/.env"

    provider = MassiveHistoricalMarketDataProvider(settings.MASSIVE_API_KEY, settings.MASSIVE_BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)

    factor_model_use_case = AnalyzeFactorModelUseCase(
        FakeHoldingRepository(), FakeMarketDataRepository(), return_series_use_case
    )

    result = await factor_model_use_case.execute(
        AnalyzeFactorModelInput(
            user_id=uuid.uuid4(),
            factor_ids=list(BENCHMARK_SYMBOLS.keys()),
            asset_symbol=ASSET_SYMBOL,
            start_date=START_DATE,
            end_date=END_DATE,
            benchmark_symbols=BENCHMARK_SYMBOLS,
        )
    )

    print(f"symbol: {ASSET_SYMBOL}")
    print(f"date_range: {START_DATE} .. {END_DATE}")
    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")
    print(f"factors_used: {[f.value for f in BENCHMARK_SYMBOLS]} (proxies: {BENCHMARK_SYMBOLS})")

    bars = repository._storage  # noqa: SLF001 -- smoke-test-only introspection
    for symbol in [ASSET_SYMBOL, *BENCHMARK_SYMBOLS.values()]:
        dates = sorted(d for (sym, d, _interval) in bars.keys() if sym == symbol)
        print(f"observations[{symbol}]: {len(dates)}" + (f" ({dates[0]}..{dates[-1]})" if dates else ""))

    for factor in result.factors:
        print(
            f"factor={factor.factor_id.value} status={factor.status.value} "
            f"exposure={factor.exposure} contribution={factor.contribution} reason={factor.reason}"
        )

    print(f"total_factor_contribution: {result.total_factor_contribution:.6f}")
    print(f"all_requested_factors_available: {all(f.status == FactorStatus.AVAILABLE for f in result.factors)}")


asyncio.run(main())
