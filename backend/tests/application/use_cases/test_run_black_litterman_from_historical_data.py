"""
Unit Tests: RunBlackLittermanFromHistoricalDataUseCase
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.application.dto.portfolio_theory_dto import (
    BlackLittermanViewInput,
    RunBlackLittermanFromHistoricalDataInput,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.application.use_cases.run_black_litterman_from_historical_data import (
    RunBlackLittermanFromHistoricalDataUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

_BASE_DATE = date(2026, 1, 1)


def _bars(symbol: str, n: int, seed: int) -> list[HistoricalPriceBar]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.0), 1.0))
    return [
        HistoricalPriceBar(
            symbol=symbol,
            date=_BASE_DATE + timedelta(days=i),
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
def use_case(provider) -> RunBlackLittermanFromHistoricalDataUseCase:
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)
    resolver = ResolveHistoricalPortfolioReturnsUseCase(return_series_use_case)
    return RunBlackLittermanFromHistoricalDataUseCase(resolver)


class TestRunBlackLittermanFromHistoricalData:
    async def test_available_with_sufficient_data(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))
        provider.set_bars("NVDA", _bars("NVDA", 60, seed=3))

        result = await use_case.execute(
            RunBlackLittermanFromHistoricalDataInput(
                symbols=["AAPL", "MSFT", "NVDA"],
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=59),
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[BlackLittermanViewInput(symbol="AAPL", view_return=0.1, confidence=0.7)],
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        assert sum(result.result.weights) == pytest.approx(1.0, abs=1e-3)
        assert result.observations_used > 0

    async def test_unavailable_when_symbol_has_no_data(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.mark_unavailable("MSFT")

        result = await use_case.execute(
            RunBlackLittermanFromHistoricalDataInput(
                symbols=["AAPL", "MSFT"],
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=59),
                equilibrium_weights=[0.5, 0.5],
                views=[],
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.reason is not None

    async def test_no_view_case_historical(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))

        result = await use_case.execute(
            RunBlackLittermanFromHistoricalDataInput(
                symbols=["AAPL", "MSFT"],
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=59),
                equilibrium_weights=[0.5, 0.5],
                views=[],
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result.posterior_returns == pytest.approx(result.result.equilibrium_returns)
