"""
Unit Tests: CalculateVarFromHistoricalDataUseCase
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.application.dto.risk_analytics_dto import (
    CalculateVarFromHistoricalDataInput,
    CalculateVarInput,
)
from app.application.use_cases.calculate_var import CalculateVarUseCase
from app.application.use_cases.calculate_var_from_historical_data import (
    CalculateVarFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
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
def use_case(provider) -> CalculateVarFromHistoricalDataUseCase:
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    return CalculateVarFromHistoricalDataUseCase(GetReturnSeriesUseCase(historical_use_case))


class TestHistoricalResolutionSuccess:
    async def test_real_returns_reach_existing_var_calculation(self, use_case, provider):
        prices = [100.0, 102.0, 99.0, 105.0, 103.0, 108.0, 101.0, 110.0, 107.0, 112.0]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        result = await use_case.execute(
            CalculateVarFromHistoricalDataInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=9),
                confidence_level=0.95,
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.observations_used == 9  # 10 bars -> 9 returns
        assert result.result is not None
        assert result.result.historical_var >= 0
        assert result.result.parametric_var >= 0
        assert result.result.conditional_var >= result.result.historical_var

    async def test_numerical_output_matches_raw_use_case_given_same_returns(self, use_case, provider):
        """Cross-check: feeding the SAME resolved returns into the raw use case must match exactly."""
        prices = [100.0, 102.0, 99.0, 105.0, 103.0, 108.0, 101.0, 110.0, 107.0, 112.0]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        expected_returns = [prices[i] / prices[i - 1] - 1 for i in range(1, len(prices))]

        result = await use_case.execute(
            CalculateVarFromHistoricalDataInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=9),
                confidence_level=0.95,
            )
        )
        expected = CalculateVarUseCase().execute(
            CalculateVarInput(returns=expected_returns, confidence_level=0.95)
        )

        assert result.result.historical_var == pytest.approx(expected.historical_var)
        assert result.result.parametric_var == pytest.approx(expected.parametric_var)
        assert result.result.conditional_var == pytest.approx(expected.conditional_var)


class TestHistoricalResolutionFailure:
    async def test_provider_unavailable_returns_unavailable_not_fabricated(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            CalculateVarFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=9)
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.reason is not None

    async def test_insufficient_observations_returns_unavailable(self, use_case, provider):
        provider.set_bars("AAPL", [_bar("AAPL", 0, 100.0)])  # 1 bar -> 0 returns

        result = await use_case.execute(
            CalculateVarFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None

    async def test_exactly_one_return_below_min_observations_returns_unavailable(
        self, use_case, provider
    ):
        provider.set_bars("AAPL", [_bar("AAPL", 0, 100.0), _bar("AAPL", 1, 101.0)])

        result = await use_case.execute(
            CalculateVarFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=1)
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.observations_used == 1

    async def test_no_data_at_all_returns_unavailable(self, use_case):
        result = await use_case.execute(
            CalculateVarFromHistoricalDataInput(
                symbol="NODATA", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=9)
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
