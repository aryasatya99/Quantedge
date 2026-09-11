"""
Live Smoke Test: Massive -> HistoricalMarketDataProvider ->
GetReturnSeriesUseCase -> EstimateFamaFrenchFromHistoricalDataUseCase

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

KNOWN LIMITATION (by design, not a defect): Fama-French SMB (Small
Minus Big) and HML (High Minus Low) factor returns require a
cross-sectional dataset across the entire market (market cap and
book-to-market ratio for many stocks), normally sourced from the Ken
French Data Library. Massive's aggregate OHLCV endpoint -- the only
endpoint verified in this integration -- does not provide this dataset,
and no other SMB/HML source is integrated into this application (see
EstimateFamaFrenchFromHistoricalDataUseCase docstring). Per the
existing, unmodified use case contract, SMB/HML are NEVER resolved
automatically and NEVER fabricated -- if the caller does not supply
them, the result is always UNAVAILABLE with an explicit reason.

This script therefore verifies what CAN be verified end-to-end with
real Massive data (asset/market return resolution feeding into the
Fama-French pipeline), and honestly reports the UNAVAILABLE outcome
for the full 3-factor estimate instead of inventing SMB/HML data to
force an AVAILABLE result.

Usage: backend/.venv/bin/python backend/scripts/live_massive_fama_french_smoke_test.py
"""

import asyncio
from datetime import date, timedelta

from app.application.dto.fama_french_dto import EstimateFamaFrenchFromHistoricalDataInput
from app.application.dto.historical_market_data_dto import GetReturnSeriesInput
from app.application.use_cases.estimate_fama_french_from_historical_data import (
    EstimateFamaFrenchFromHistoricalDataUseCase,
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
    ff_use_case = EstimateFamaFrenchFromHistoricalDataUseCase(return_series_use_case)

    print(f"symbol: {ASSET_SYMBOL} (market benchmark: {MARKET_SYMBOL})")
    print(f"date_range: {START_DATE} .. {END_DATE}")
    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")

    # Step 1: confirm asset/market returns DO resolve correctly from real Massive
    # data (this part of the pipeline is fully verifiable) -- called directly
    # via GetReturnSeriesUseCase since the FF use case short-circuits to
    # UNAVAILABLE *before* fetching when SMB/HML are absent (see Step 2).
    for symbol in (ASSET_SYMBOL, MARKET_SYMBOL):
        return_series = await return_series_use_case.execute(
            GetReturnSeriesInput(symbol=symbol, start_date=START_DATE, end_date=END_DATE)
        )
        print(
            f"real_observations[{symbol}]: {len(return_series.returns)} returns "
            f"({return_series.dates[0]}..{return_series.dates[-1]})"
        )

    # Step 2: the actual, unmodified use case -- without SMB/HML it MUST report
    # UNAVAILABLE, never fabricate the missing factors.
    result_without_factors = await ff_use_case.execute(
        EstimateFamaFrenchFromHistoricalDataInput(
            asset_symbol=ASSET_SYMBOL,
            market_symbol=MARKET_SYMBOL,
            start_date=START_DATE,
            end_date=END_DATE,
            risk_free_rate=RISK_FREE_RATE,
            smb_returns=None,
            hml_returns=None,
        )
    )

    print(f"status_without_smb_hml: {result_without_factors.status.value}")
    print(f"reason: {result_without_factors.reason}")
    assert result_without_factors.status == AnalysisAvailability.UNAVAILABLE
    assert result_without_factors.result is None

    print(
        "factor_observations_used (SMB/HML): 0 -- NOT AVAILABLE. This application has no "
        "integration with the Ken French Data Library or any equivalent cross-sectional "
        "factor dataset, and Massive's aggregate OHLCV endpoint does not provide one. "
        "SMB/HML are never fabricated; per the existing use case contract, the full "
        "Fama-French 3-factor result is correctly reported as UNAVAILABLE rather than "
        "producing a fake result."
    )
    print("model_outputs: N/A (UNAVAILABLE -- no SMB/HML data source)")


asyncio.run(main())
