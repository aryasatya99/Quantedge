"""
Unit Tests: CalculateKellyFromHistoricalDataUseCase
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.application.dto.kelly_dto import CalculateKellyFromHistoricalDataInput, CalculateKellyInput
from app.application.use_cases.calculate_kelly import CalculateKellyUseCase
from app.application.use_cases.calculate_kelly_from_historical_data import (
    CalculateKellyFromHistoricalDataUseCase,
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
def use_case(provider) -> CalculateKellyFromHistoricalDataUseCase:
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    return CalculateKellyFromHistoricalDataUseCase(GetReturnSeriesUseCase(historical_use_case))


class TestHistoricalResolutionSuccess:
    async def test_real_returns_reach_existing_continuous_kelly_formula(self, use_case, provider):
        rng = np.random.default_rng(7)
        prices = [100.0]
        for _ in range(99):
            prices.append(max(prices[-1] + rng.normal(0.3, 1.0), 1.0))
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        result = await use_case.execute(
            CalculateKellyFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=99)
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.observations_used == 99
        assert result.expected_return is not None
        assert result.variance is not None
        assert result.result is not None
        assert result.result.kelly_fraction >= 0

    async def test_numerical_output_matches_raw_continuous_kelly_given_same_stats(
        self, use_case, provider
    ):
        rng = np.random.default_rng(11)
        prices = [100.0]
        for _ in range(99):
            prices.append(max(prices[-1] + rng.normal(0.3, 1.0), 1.0))
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        returns = [prices[i] / prices[i - 1] - 1 for i in range(1, len(prices))]
        expected_mean = float(np.mean(returns))
        expected_var = float(np.var(returns, ddof=1))

        result = await use_case.execute(
            CalculateKellyFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=99)
            )
        )
        expected = CalculateKellyUseCase().execute(
            CalculateKellyInput(mode="continuous", expected_return=expected_mean, variance=expected_var)
        )

        assert result.expected_return == pytest.approx(expected_mean)
        assert result.variance == pytest.approx(expected_var)
        assert result.result.kelly_fraction == pytest.approx(expected.kelly_fraction)
        assert result.result.half_kelly_fraction == pytest.approx(expected.half_kelly_fraction)
        assert result.result.expected_growth_rate == pytest.approx(expected.expected_growth_rate)


class TestHistoricalResolutionFailure:
    async def test_provider_unavailable_returns_unavailable(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            CalculateKellyFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=9)
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.reason is not None

    async def test_flat_prices_zero_variance_returns_unavailable_not_fabricated(
        self, use_case, provider
    ):
        """Perfectly flat prices -> variance == 0 -> continuous_kelly's ValueError must map to UNAVAILABLE."""
        provider.set_bars("AAPL", [_bar("AAPL", i, 100.0) for i in range(10)])

        result = await use_case.execute(
            CalculateKellyFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=9)
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.reason is not None

    async def test_insufficient_observations_returns_unavailable(self, use_case, provider):
        provider.set_bars("AAPL", [_bar("AAPL", 0, 100.0)])

        result = await use_case.execute(
            CalculateKellyFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None

    async def test_exactly_one_return_below_min_observations_returns_unavailable(
        self, use_case, provider
    ):
        """
        2 bars -> exactly 1 return, which PASSES ReturnSeriesService's own
        minimum (>=1 return) but fails this use case's own
        _MIN_OBSERVATIONS=2 gate -- a distinct code path from total
        resolution failure.
        """
        provider.set_bars("AAPL", [_bar("AAPL", 0, 100.0), _bar("AAPL", 1, 101.0)])

        result = await use_case.execute(
            CalculateKellyFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=1)
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.observations_used == 1
