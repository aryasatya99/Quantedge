"""
Unit Tests: CompareReturnPredictionModelsFromHistoricalDataUseCase
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.application.dto.ml_dto import CompareReturnPredictionModelsFromHistoricalDataInput
from app.application.use_cases.compare_return_prediction_models_from_historical_data import (
    CompareReturnPredictionModelsFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository


def _prices(n: int, seed: int = 7) -> list[float]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.0), 1.0))
    return prices


def _bars(symbol: str, n: int, seed: int = 7) -> list[HistoricalPriceBar]:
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
        for i, p in enumerate(_prices(n, seed))
    ]


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def use_case(provider) -> CompareReturnPredictionModelsFromHistoricalDataUseCase:
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return CompareReturnPredictionModelsFromHistoricalDataUseCase(historical_use_case)


class TestCompareReturnPredictionModelsFromHistoricalData:
    async def test_available_when_sufficient_historical_data(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 120))

        result = await use_case.execute(
            CompareReturnPredictionModelsFromHistoricalDataInput(
                symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 6, 1)
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        assert len(result.result.results) == 2
        assert {r.model_type for r in result.result.results} == {"xgboost", "random_forest"}

    async def test_unavailable_when_provider_has_no_data(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            CompareReturnPredictionModelsFromHistoricalDataInput(
                symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 6, 1)
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.reason is not None

    async def test_unavailable_when_insufficient_raw_observations(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 30))

        result = await use_case.execute(
            CompareReturnPredictionModelsFromHistoricalDataInput(
                symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 2, 1)
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.observations_used == 30

    async def test_both_models_share_identical_test_set(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 120))

        result = await use_case.execute(
            CompareReturnPredictionModelsFromHistoricalDataInput(
                symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 6, 1)
            )
        )

        actual_sets = [tuple(r.actual_returns) for r in result.result.results]
        assert actual_sets[0] == actual_sets[1]
