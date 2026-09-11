"""
Unit Tests: ResolveHistoricalPortfolioReturnsUseCase
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository


def _bars(symbol: str, n: int, seed: int) -> list[HistoricalPriceBar]:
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
def use_case(provider) -> ResolveHistoricalPortfolioReturnsUseCase:
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)
    return ResolveHistoricalPortfolioReturnsUseCase(return_series_use_case)


class TestResolveHistoricalPortfolioReturns:
    async def test_available_with_multiple_symbols(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))
        provider.set_bars("NVDA", _bars("NVDA", 60, seed=3))

        resolution = await use_case.execute(
            symbols=["AAPL", "MSFT", "NVDA"],
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 15),
        )

        assert resolution.returns_matrix is not None
        assert resolution.reason is None
        assert len(resolution.returns_matrix) == resolution.observations_used
        assert all(len(row) == 3 for row in resolution.returns_matrix)

    async def test_unavailable_when_one_symbol_has_no_data(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.mark_unavailable("MSFT")

        resolution = await use_case.execute(
            symbols=["AAPL", "MSFT"],
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 15),
        )

        assert resolution.returns_matrix is None
        assert resolution.reason is not None
        assert "MSFT" in resolution.reason

    async def test_unavailable_when_insufficient_overlap(self, use_case, provider):
        provider.set_bars("AAPL", [_bars("AAPL", 1, seed=1)[0]])
        provider.set_bars("MSFT", [_bars("MSFT", 1, seed=2)[0]])

        resolution = await use_case.execute(
            symbols=["AAPL", "MSFT"],
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 1),
        )

        assert resolution.returns_matrix is None
        assert resolution.observations_used == 0

    async def test_provider_called_once_per_symbol(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))

        await use_case.execute(
            symbols=["AAPL", "MSFT"],
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 15),
        )

        assert provider.call_count == 2

    async def test_returns_matrix_column_order_matches_symbol_order(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))

        resolution_ab = await use_case.execute(
            symbols=["AAPL", "MSFT"],
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 15),
        )
        resolution_ba = await use_case.execute(
            symbols=["MSFT", "AAPL"],
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 15),
        )

        first_row_ab = resolution_ab.returns_matrix[0]
        first_row_ba = resolution_ba.returns_matrix[0]
        assert first_row_ab[0] == pytest.approx(first_row_ba[1])
        assert first_row_ab[1] == pytest.approx(first_row_ba[0])


class TestExecuteWithDates:
    """Milestone 20 -- varian `execute()` yang JUGA mengembalikan tanggal irisan."""

    async def test_dates_align_1to1_with_returns_matrix(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))

        resolution = await use_case.execute_with_dates(
            symbols=["AAPL", "MSFT"],
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 15),
        )

        assert resolution.dates is not None
        assert resolution.returns_matrix is not None
        assert len(resolution.dates) == len(resolution.returns_matrix)
        assert resolution.dates == sorted(resolution.dates)

    async def test_dates_and_matrix_match_plain_execute(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))

        plain = await use_case.execute(
            symbols=["AAPL", "MSFT"], start_date=date(2026, 1, 1), end_date=date(2026, 3, 15)
        )
        with_dates = await use_case.execute_with_dates(
            symbols=["AAPL", "MSFT"], start_date=date(2026, 1, 1), end_date=date(2026, 3, 15)
        )

        assert with_dates.returns_matrix == plain.returns_matrix
        assert with_dates.observations_used == plain.observations_used

    async def test_unavailable_when_one_symbol_has_no_data(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.mark_unavailable("MSFT")

        resolution = await use_case.execute_with_dates(
            symbols=["AAPL", "MSFT"], start_date=date(2026, 1, 1), end_date=date(2026, 3, 15)
        )

        assert resolution.dates is None
        assert resolution.returns_matrix is None
        assert resolution.reason is not None
        assert "MSFT" in resolution.reason

    async def test_unavailable_when_insufficient_overlap(self, use_case, provider):
        provider.set_bars("AAPL", [_bars("AAPL", 1, seed=1)[0]])
        provider.set_bars("MSFT", [_bars("MSFT", 1, seed=2)[0]])

        resolution = await use_case.execute_with_dates(
            symbols=["AAPL", "MSFT"], start_date=date(2026, 1, 1), end_date=date(2026, 1, 1)
        )

        assert resolution.dates is None
        assert resolution.returns_matrix is None
        assert resolution.observations_used == 0
