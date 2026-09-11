"""
Unit Tests: RunMonteCarloFromHistoricalDataUseCase
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.dto.risk_analytics_dto import RunMonteCarloFromHistoricalDataInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.run_monte_carlo_from_historical_data import (
    RunMonteCarloFromHistoricalDataUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

_BASE_DATE = date(2026, 1, 1)
_TRADING_DAYS_PER_YEAR = 252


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
def historical_repository() -> FakeHistoricalPriceRepository:
    return FakeHistoricalPriceRepository()


@pytest.fixture
def use_case(provider, historical_repository) -> RunMonteCarloFromHistoricalDataUseCase:
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    return RunMonteCarloFromHistoricalDataUseCase(
        GetReturnSeriesUseCase(historical_use_case), historical_use_case
    )


class TestHistoricalResolutionSuccess:
    async def test_real_prices_derive_correct_gbm_parameters(self, use_case, provider):
        rng = np.random.default_rng(3)
        prices = [100.0]
        for _ in range(99):
            prices.append(max(prices[-1] + rng.normal(0.2, 1.2), 1.0))
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        returns = [prices[i] / prices[i - 1] - 1 for i in range(1, len(prices))]
        expected_return = float(np.mean(returns)) * _TRADING_DAYS_PER_YEAR
        expected_volatility = float(np.std(returns, ddof=1)) * np.sqrt(_TRADING_DAYS_PER_YEAR)

        result = await use_case.execute(
            RunMonteCarloFromHistoricalDataInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=99),
                num_simulations=500,
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.observations_used == 99
        assert result.initial_price == pytest.approx(prices[-1])
        assert result.expected_return == pytest.approx(expected_return)
        assert result.volatility == pytest.approx(expected_volatility)
        assert result.result is not None
        assert result.result.mean_final_price > 0

    async def test_only_one_provider_call_per_symbol_despite_dual_internal_fetch(
        self, use_case, provider
    ):
        """
        The use case internally calls BOTH GetReturnSeriesUseCase (returns)
        and GetHistoricalMarketDataUseCase (prices) for the SAME symbol --
        FakeHistoricalMarketDataProvider's call_count proves the repository
        cache-aside path is what prevents a second real upstream call (the
        second internal fetch hits the now-warm Postgres-equivalent cache,
        not the provider again).
        """
        prices = [100.0 + i * 0.5 for i in range(60)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        await use_case.execute(
            RunMonteCarloFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=59)
            )
        )

        assert provider.call_count == 1


class TestHistoricalResolutionFailure:
    async def test_provider_unavailable_returns_unavailable_with_no_derived_params(
        self, use_case, provider
    ):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            RunMonteCarloFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=9)
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.initial_price is None
        assert result.expected_return is None
        assert result.volatility is None

    async def test_insufficient_observations_returns_unavailable(self, use_case, provider):
        provider.set_bars("AAPL", [_bar("AAPL", 0, 100.0)])

        result = await use_case.execute(
            RunMonteCarloFromHistoricalDataInput(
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
            RunMonteCarloFromHistoricalDataInput(
                symbol="AAPL", start_date=_BASE_DATE, end_date=_BASE_DATE + timedelta(days=1)
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
