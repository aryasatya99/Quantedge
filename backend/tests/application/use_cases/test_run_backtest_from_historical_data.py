"""
Unit Tests: RunBacktestFromHistoricalDataUseCase
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.application.dto.backtest_dto import RunBacktestFromHistoricalDataInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_backtest_from_historical_data import (
    RunBacktestFromHistoricalDataUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository


def _bars(symbol: str, n: int, seed: int = 4) -> list[HistoricalPriceBar]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.0), 1.0))
    return [
        HistoricalPriceBar(
            symbol=symbol,
            date=date(2026, 1, 1) + timedelta(days=i),
            interval=PriceInterval.DAILY,
            open=Decimal(str(p)),
            high=Decimal(str(p)),
            low=Decimal(str(p)),
            close=Decimal(str(p)),
            adjusted_close=Decimal(str(p)),
            volume=1000,
        )
        for i, p in enumerate(prices)
    ]


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def use_case(provider) -> RunBacktestFromHistoricalDataUseCase:
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return RunBacktestFromHistoricalDataUseCase(historical_use_case)


class TestRunBacktestFromHistoricalData:
    async def test_available_when_sufficient_historical_data(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 100))

        result = await use_case.execute(
            RunBacktestFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
                short_window=5,
                long_window=15,
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        assert result.observations_used == 100
        assert len(result.result.equity_curve) == 100

    async def test_unavailable_when_provider_has_no_data(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            RunBacktestFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 1),
                short_window=5,
                long_window=15,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.reason is not None

    async def test_unavailable_when_insufficient_observations(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 10))

        result = await use_case.execute(
            RunBacktestFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
                short_window=5,
                long_window=15,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.observations_used == 10
        assert "60" in result.reason

    async def test_include_trades_populates_trades_and_stats(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 100))

        result = await use_case.execute(
            RunBacktestFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
                short_window=5,
                long_window=15,
                include_trades=True,
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result.trades is not None
        assert result.result.trade_stats is not None

    async def test_unavailable_when_invalid_date_range(self, use_case):
        result = await use_case.execute(
            RunBacktestFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 4, 1),
                end_date=date(2026, 1, 1),
                short_window=5,
                long_window=15,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
