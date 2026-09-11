"""
Unit Tests: AnalyzeCapmFromHistoricalDataUseCase
"""

from datetime import date
from decimal import Decimal

import pytest

from app.application.dto.portfolio_theory_dto import AnalyzeCapmFromHistoricalDataInput
from app.application.use_cases.analyze_capm_from_historical_data import (
    AnalyzeCapmFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository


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
def use_case(provider) -> AnalyzeCapmFromHistoricalDataUseCase:
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return AnalyzeCapmFromHistoricalDataUseCase(GetReturnSeriesUseCase(historical_use_case))


class TestAnalyzeCapmFromHistoricalData:
    async def test_available_when_sufficient_aligned_data(self, use_case, provider):
        asset_prices = [100, 101, 103, 102, 105, 107, 106, 108, 110, 109]
        market_prices = [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8]
        provider.set_bars("AAPL", [_bar("AAPL", i + 1, p) for i, p in enumerate(asset_prices)])
        provider.set_bars("SPY", [_bar("SPY", i + 1, p) for i, p in enumerate(market_prices)])

        result = await use_case.execute(
            AnalyzeCapmFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        assert result.observations_used == 9  # 10 prices -> 9 returns

    async def test_unavailable_when_provider_has_no_data(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            AnalyzeCapmFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.reason is not None

    async def test_unavailable_when_invalid_date_range(self, use_case):
        result = await use_case.execute(
            AnalyzeCapmFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 10),
                end_date=date(2026, 1, 1),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE

    async def test_unavailable_when_invalid_symbol(self, use_case):
        result = await use_case.execute(
            AnalyzeCapmFromHistoricalDataInput(
                asset_symbol="",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE

    async def test_unavailable_when_insufficient_overlapping_observations(
        self, use_case, provider
    ):
        provider.set_bars("AAPL", [_bar("AAPL", 1, 100)])
        provider.set_bars("SPY", [_bar("SPY", 1, 50)])

        result = await use_case.execute(
            AnalyzeCapmFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 1),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.observations_used == 0

    async def test_partial_date_overlap_reduces_observations_used(self, use_case, provider):
        asset_prices = [100, 101, 103, 102, 105, 107, 106, 108, 110, 109]
        provider.set_bars("AAPL", [_bar("AAPL", i + 1, p) for i, p in enumerate(asset_prices)])
        # SPY hanya punya data untuk 5 hari pertama -- overlap parsial.
        provider.set_bars("SPY", [_bar("SPY", i + 1, 50 + i) for i in range(5)])

        result = await use_case.execute(
            AnalyzeCapmFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.observations_used == 4  # 5 bars -> 4 returns, semuanya overlap

    async def test_risk_free_rate_is_passed_through_not_fabricated(self, use_case, provider):
        asset_prices = [100, 101, 103, 102, 105, 107, 106, 108, 110, 109]
        market_prices = [50, 50.5, 51, 51.2, 52, 52.5, 52.2, 53, 53.5, 53.8]
        provider.set_bars("AAPL", [_bar("AAPL", i + 1, p) for i, p in enumerate(asset_prices)])
        provider.set_bars("SPY", [_bar("SPY", i + 1, p) for i, p in enumerate(market_prices)])

        result_low_rf = await use_case.execute(
            AnalyzeCapmFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
                risk_free_rate=0.0,
            )
        )
        result_high_rf = await use_case.execute(
            AnalyzeCapmFromHistoricalDataInput(
                asset_symbol="AAPL",
                market_symbol="SPY",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
                risk_free_rate=0.10,
            )
        )

        # Beta sama (tidak bergantung risk_free_rate), tapi expected_return/alpha berbeda.
        assert result_low_rf.result.beta == pytest.approx(result_high_rf.result.beta)
        assert result_low_rf.result.expected_return != result_high_rf.result.expected_return
