"""
Unit Tests: RunStressTestFromHistoricalDataUseCase
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.application.dto.risk_analytics_dto import RunStressTestFromHistoricalDataInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_stress_test_from_historical_data import (
    RunStressTestFromHistoricalDataUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

_BASE_DATE = date(2026, 1, 1)


def _bar(symbol: str, day_offset: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=_BASE_DATE + timedelta(days=day_offset),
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
def use_case(provider) -> RunStressTestFromHistoricalDataUseCase:
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    return RunStressTestFromHistoricalDataUseCase(historical_use_case)


class TestRunStressTestFromHistoricalData:
    async def test_portfolio_value_derived_from_last_close_and_shares(self, use_case, provider):
        provider.set_bars("AAPL", [_bar("AAPL", i, 100.0 + i) for i in range(10)])

        result = await use_case.execute(
            RunStressTestFromHistoricalDataInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=9),
                shares=10,
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.last_close == pytest.approx(109.0)
        assert result.portfolio_value == pytest.approx(1090.0)
        assert result.result is not None
        assert len(result.result) == 4
        assert result.observations_used == 10

    async def test_scenario_shocks_match_existing_stress_testing_service(self, use_case, provider):
        """Proves NO second/duplicate stress-formula was introduced -- the shock
        percentages and math must be byte-identical to StressTestingService."""
        from app.domain.services.stress_testing_service import StressTestingService

        provider.set_bars("AAPL", [_bar("AAPL", i, 50.0) for i in range(5)])

        result = await use_case.execute(
            RunStressTestFromHistoricalDataInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=4),
                shares=2,
            )
        )

        expected_portfolio_value = 2 * 50.0
        expected = StressTestingService.run_all_historical_scenarios(expected_portfolio_value)

        assert [r.scenario for r in result.result] == [e.scenario for e in expected]
        assert [r.portfolio_value_after for r in result.result] == pytest.approx(
            [e.portfolio_value_after for e in expected]
        )

    async def test_unavailable_when_provider_has_no_data(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            RunStressTestFromHistoricalDataInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=9),
                shares=1,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.reason is not None
        assert result.last_close is None
        assert result.portfolio_value is None

    async def test_unavailable_when_no_bars_at_all(self, use_case, provider):
        provider.set_bars("AAPL", [])

        result = await use_case.execute(
            RunStressTestFromHistoricalDataInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=9),
                shares=1,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.observations_used == 0
