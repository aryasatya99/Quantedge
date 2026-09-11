"""
Unit Tests: EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase
"""

from datetime import date
from decimal import Decimal

import pytest

from app.application.dto.fama_french_dto import (
    EstimateFamaFrenchFiveFactorFromHistoricalDataInput,
)
from app.application.use_cases.estimate_fama_french_five_factor_from_historical_data import (
    EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

_ASSET_PRICES = [100, 101, 103, 102, 105, 107, 106, 108, 110, 109, 111, 113]
_MARKET_PRICES = [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8, 54.1, 54.6]
# 12 prices -> 11 returns; FF5 needs >= 5 + 2 = 7 observations (well satisfied).
_NUM_RETURNS = 11


def _bar(symbol: str, day: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=date(2026, 1, day),
        interval=PriceInterval.DAILY,
        open=Decimal(str(close)),
        high=Decimal(str(close)),
        low=Decimal(str(close)),
        close=Decimal(str(close)),
        adjusted_close=Decimal(str(close)),
        volume=1000,
    )


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def use_case(provider) -> EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase:
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase(
        GetReturnSeriesUseCase(historical_use_case)
    )


def _seed_prices(provider, symbol: str, prices: list[float]) -> None:
    provider.set_bars(symbol, [_bar(symbol, i + 1, p) for i, p in enumerate(prices)])


class TestEstimateFamaFrenchFiveFactorFromHistoricalData:
    async def test_unavailable_when_factors_not_supplied(self, use_case, provider):
        _seed_prices(provider, "AAPL", _ASSET_PRICES)
        _seed_prices(provider, "SPY", _MARKET_PRICES)

        result = await use_case.execute(
            EstimateFamaFrenchFiveFactorFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 12),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert "SMB" in result.reason
        assert "RMW" in result.reason
        assert "CMA" in result.reason
        assert result.result is None

    async def test_unavailable_when_only_some_factors_supplied(self, use_case, provider):
        """SMB/HML alone (FF3-style) is NOT sufficient for FF5 -- RMW/CMA still required."""
        _seed_prices(provider, "AAPL", _ASSET_PRICES)
        _seed_prices(provider, "SPY", _MARKET_PRICES)

        result = await use_case.execute(
            EstimateFamaFrenchFiveFactorFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 12),
                smb_returns=[0.001] * _NUM_RETURNS,
                hml_returns=[-0.001] * _NUM_RETURNS,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None

    async def test_available_when_all_factors_supplied_and_aligned(self, use_case, provider):
        _seed_prices(provider, "AAPL", _ASSET_PRICES)
        _seed_prices(provider, "SPY", _MARKET_PRICES)

        result = await use_case.execute(
            EstimateFamaFrenchFiveFactorFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 12),
                smb_returns=[0.001, -0.002, 0.0015, 0.0, -0.001, 0.002, -0.0005, 0.001, 0.0, -0.0015, 0.0005],
                hml_returns=[-0.001, 0.001, -0.0005, 0.002, 0.0, -0.001, 0.0015, -0.0005, 0.001, 0.0, -0.002],
                rmw_returns=[0.0005, 0.0, -0.001, 0.001, -0.0005, 0.0, 0.0015, -0.001, 0.0, 0.0005, -0.0015],
                cma_returns=[-0.0005, 0.001, 0.0, -0.0015, 0.0005, -0.001, 0.0, 0.0015, -0.0005, 0.001, 0.0],
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        assert result.observations_used == _NUM_RETURNS
        assert result.result.beta_market is not None

    async def test_unavailable_when_factor_length_mismatch(self, use_case, provider):
        _seed_prices(provider, "AAPL", _ASSET_PRICES)
        _seed_prices(provider, "SPY", _MARKET_PRICES)

        result = await use_case.execute(
            EstimateFamaFrenchFiveFactorFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 12),
                smb_returns=[0.001, 0.002],  # wrong length (should be 11)
                hml_returns=[0.001] * _NUM_RETURNS,
                rmw_returns=[0.001] * _NUM_RETURNS,
                cma_returns=[0.001] * _NUM_RETURNS,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert "smb_returns" in result.reason

    async def test_unavailable_when_provider_fails(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            EstimateFamaFrenchFiveFactorFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 12),
                smb_returns=[0.001] * _NUM_RETURNS,
                hml_returns=[0.001] * _NUM_RETURNS,
                rmw_returns=[0.001] * _NUM_RETURNS,
                cma_returns=[0.001] * _NUM_RETURNS,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE

    async def test_unavailable_when_insufficient_overlap(self, use_case, provider):
        _seed_prices(provider, "AAPL", [100])
        _seed_prices(provider, "SPY", [50])

        result = await use_case.execute(
            EstimateFamaFrenchFiveFactorFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 1),
                smb_returns=[0.001],
                hml_returns=[0.001],
                rmw_returns=[0.001],
                cma_returns=[0.001],
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE

    async def test_never_fabricates_factor_coefficients(self, use_case, provider):
        _seed_prices(provider, "AAPL", _ASSET_PRICES)
        _seed_prices(provider, "SPY", _MARKET_PRICES)

        result = await use_case.execute(
            EstimateFamaFrenchFiveFactorFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 12),
            )
        )

        assert result.result is None
