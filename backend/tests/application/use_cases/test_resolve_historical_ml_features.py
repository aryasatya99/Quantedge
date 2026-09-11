"""
Unit Tests: ResolveHistoricalMlFeaturesUseCase

Termasuk bukti eksplisit anti-leakage: fitur/harga terpotong SECARA
SEJAJAR di warm-up, dan mengubah harga SETELAH suatu index tidak
mengubah fitur di index tersebut.
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.resolve_historical_ml_features import (
    ResolveHistoricalMlFeaturesUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.services.ml.signal_feature_engineering_service import (
    FEATURE_COLUMNS,
    SignalFeatureEngineeringService,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository


def _prices(n: int, seed: int = 11) -> list[float]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.0), 1.0))
    return prices


def _bars(symbol: str, n: int, seed: int = 11) -> list[HistoricalPriceBar]:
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
def use_case(provider) -> ResolveHistoricalMlFeaturesUseCase:
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return ResolveHistoricalMlFeaturesUseCase(historical_use_case)


class TestResolveHistoricalMlFeatures:
    async def test_returns_aligned_features_and_prices_when_sufficient(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 120))

        resolution = await use_case.execute(
            symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 6, 1)
        )

        assert resolution.features is not None
        assert resolution.prices is not None
        assert resolution.reason is None
        assert len(resolution.features) == len(resolution.prices)
        assert resolution.feature_names == FEATURE_COLUMNS
        assert resolution.observations_used == 120
        # warm-up (sma_50) terpotong -- panjang hasil < panjang mentah.
        assert len(resolution.prices) < 120

    async def test_unavailable_when_provider_has_no_data(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        resolution = await use_case.execute(
            symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 6, 1)
        )

        assert resolution.features is None
        assert resolution.prices is None
        assert resolution.reason is not None
        assert resolution.observations_used == 0

    async def test_unavailable_when_insufficient_raw_observations(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 30))

        resolution = await use_case.execute(
            symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 2, 1)
        )

        assert resolution.features is None
        assert resolution.prices is None
        assert resolution.observations_used == 30

    async def test_provider_called_exactly_once(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 120))

        await use_case.execute(
            symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 6, 1)
        )

        assert provider.call_count == 1


class TestNoLookAheadLeakageInResolver:
    def test_truncated_features_row_unchanged_when_future_prices_change(self):
        prices = pd.Series(_prices(120))
        features_original = SignalFeatureEngineeringService.build_features(prices)[
            FEATURE_COLUMNS
        ]
        first_valid = features_original.dropna().index.min()

        mutated_prices = prices.copy()
        mutated_prices.iloc[80:] = mutated_prices.iloc[80:] * 3.0
        features_mutated = SignalFeatureEngineeringService.build_features(mutated_prices)[
            FEATURE_COLUMNS
        ]

        # Baris [70] (< 80, sebelum mutasi) HARUS identik.
        pd.testing.assert_series_equal(
            features_original.loc[70], features_mutated.loc[70], check_names=False
        )
        assert first_valid < 70

    def test_features_and_prices_remain_index_aligned_after_truncation(self):
        prices = pd.Series(_prices(120))
        features_df = SignalFeatureEngineeringService.build_features(prices)[FEATURE_COLUMNS]
        first_valid_index = features_df.dropna().index.min()

        truncated_features = features_df.loc[first_valid_index:]
        truncated_prices = prices.loc[first_valid_index:]

        assert len(truncated_features) == len(truncated_prices)
        assert not truncated_features.isna().any().any()
        assert list(truncated_features.index) == list(truncated_prices.index)
