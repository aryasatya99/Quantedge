"""
Unit Tests: CompareMlStrategyToBaselineFromHistoricalDataUseCase
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.application.dto.ml_strategy_comparison_dto import (
    CompareMlStrategyToBaselineFromHistoricalDataInput,
)
from app.application.use_cases.compare_ml_strategy_to_baseline_from_historical_data import (
    CompareMlStrategyToBaselineFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.resolve_historical_ml_features import (
    ResolveHistoricalMlFeaturesUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository


def _bars(symbol: str, n: int, seed: int = 13) -> list[HistoricalPriceBar]:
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
def use_case(provider) -> CompareMlStrategyToBaselineFromHistoricalDataUseCase:
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    resolver = ResolveHistoricalMlFeaturesUseCase(historical_use_case)
    return CompareMlStrategyToBaselineFromHistoricalDataUseCase(resolver)


class TestCompareMlStrategyToBaselineFromHistoricalData:
    async def test_available_when_sufficient_historical_data(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 150))

        result = await use_case.execute(
            CompareMlStrategyToBaselineFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
                training_window=40,
                retrain_every=10,
                min_training_observations=10,
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        assert isinstance(result.result.ml_outperformed, bool)
        assert result.observations_used == 150

    async def test_unavailable_when_provider_has_no_data(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            CompareMlStrategyToBaselineFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.reason is not None

    async def test_unavailable_when_insufficient_raw_observations(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 30))

        result = await use_case.execute(
            CompareMlStrategyToBaselineFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 2, 1),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.observations_used == 30

    async def test_provider_called_exactly_once_for_both_ml_and_baseline(
        self, use_case, provider
    ):
        provider.set_bars("AAPL", _bars("AAPL", 150))

        await use_case.execute(
            CompareMlStrategyToBaselineFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
                training_window=40,
                retrain_every=10,
                min_training_observations=10,
            )
        )

        # SATU resolusi historis dipakai KEDUA sisi (ML & baseline) --
        # TIDAK ADA permintaan data historis kedua untuk baseline.
        assert provider.call_count == 1

    async def test_include_trades_populates_both_sides(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 150))

        result = await use_case.execute(
            CompareMlStrategyToBaselineFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
                training_window=40,
                retrain_every=10,
                min_training_observations=10,
                include_trades=True,
            )
        )

        assert result.result.ml_trades is not None
        assert result.result.baseline_trades is not None
