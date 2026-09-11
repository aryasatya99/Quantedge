"""
Unit Tests: PredictReturnFromHistoricalDataUseCase

Termasuk bukti eksplisit anti-leakage (bukan cuma dokumentasi):
fitur di baris [i] tidak berubah kalau harga SETELAH index [i] diubah,
dan target tidak pernah bocor ke matriks fitur.
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from app.application.dto.ml_dto import PredictReturnFromHistoricalDataInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.predict_return_from_historical_data import (
    PredictReturnFromHistoricalDataUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.services.ml.signal_feature_engineering_service import (
    FEATURE_COLUMNS,
    SignalFeatureEngineeringService,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository


def _bar(symbol: str, offset_days: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=date(2026, 1, 1) + timedelta(days=offset_days),
        interval=PriceInterval.DAILY,
        open=Decimal(str(close)),
        high=Decimal(str(close)),
        low=Decimal(str(close)),
        close=Decimal(str(close)),
        adjusted_close=Decimal(str(close)),
        volume=1000,
    )


def _prices(n: int, seed: int = 7) -> list[float]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.0), 1.0))
    return prices


def _bars(symbol: str, n: int, seed: int = 7) -> list[HistoricalPriceBar]:
    return [_bar(symbol, i, p) for i, p in enumerate(_prices(n, seed))]


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def use_case(provider) -> PredictReturnFromHistoricalDataUseCase:
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return PredictReturnFromHistoricalDataUseCase(historical_use_case)


class TestPredictReturnFromHistoricalData:
    async def test_available_when_sufficient_historical_data(self, use_case, provider):
        provider.set_bars("AAPL", _bars("AAPL", 120))

        result = await use_case.execute(
            PredictReturnFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        assert result.result.feature_names == FEATURE_COLUMNS
        assert result.observations_used == 120

    async def test_unavailable_when_provider_has_no_data(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            PredictReturnFromHistoricalDataInput(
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
            PredictReturnFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 2, 1),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.observations_used == 30

    async def test_unavailable_when_invalid_date_range(self, use_case):
        result = await use_case.execute(
            PredictReturnFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 6, 1),
                end_date=date(2026, 1, 1),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE

    async def test_prediction_horizon_changes_target_but_not_feature_names(
        self, use_case, provider
    ):
        provider.set_bars("AAPL", _bars("AAPL", 150))

        result_h1 = await use_case.execute(
            PredictReturnFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
                prediction_horizon=1,
            )
        )
        result_h5 = await use_case.execute(
            PredictReturnFromHistoricalDataInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
                prediction_horizon=5,
            )
        )

        assert result_h1.status == AnalysisAvailability.AVAILABLE
        assert result_h5.status == AnalysisAvailability.AVAILABLE
        assert result_h1.result.feature_names == result_h5.result.feature_names
        # Different horizon -> different target series -> different actual_returns.
        assert result_h1.result.actual_returns != result_h5.result.actual_returns


class TestNoLookAheadLeakage:
    """
    Bukti eksplisit (bukan hanya dokumentasi) bahwa fitur di baris [i]
    HANYA memakai data <= index [i], dan target TIDAK PERNAH bocor ke
    matriks fitur.
    """

    def test_feature_row_unchanged_when_future_prices_change(self):
        prices = pd.Series(_prices(120))
        features_original = SignalFeatureEngineeringService.build_features(prices)[
            FEATURE_COLUMNS
        ]

        # Mengubah harga SETELAH index 60 (masa depan relatif terhadap
        # baris 60) TIDAK BOLEH mengubah fitur di baris 60 -- kalau
        # berubah berarti ada look-ahead di feature engineering.
        mutated_prices = prices.copy()
        mutated_prices.iloc[61:] = mutated_prices.iloc[61:] * 5.0
        features_mutated = SignalFeatureEngineeringService.build_features(mutated_prices)[
            FEATURE_COLUMNS
        ]

        pd.testing.assert_series_equal(
            features_original.iloc[60], features_mutated.iloc[60], check_names=False
        )
        # Baris SETELAH mutasi HARUS berbeda (sanity check bahwa mutasi
        # benar-benar berefek, membuktikan test ini bukan tautologi).
        assert not features_original.iloc[65].equals(features_mutated.iloc[65])

    def test_target_uses_strictly_future_data_relative_to_row(self):
        prices = pd.Series(_prices(30))
        horizon = 1
        target = prices.pct_change(horizon).shift(-horizon)

        for i in range(len(prices) - horizon):
            expected = prices.iloc[i + horizon] / prices.iloc[i] - 1
            assert target.iloc[i] == pytest.approx(expected)

        # Baris tanpa "masa depan" yang cukup HARUS NaN, TIDAK PERNAH
        # diisi/dikarang.
        assert pd.isna(target.iloc[-horizon])

    def test_feature_columns_never_include_the_target_column(self):
        prices = pd.Series(_prices(120))
        features = SignalFeatureEngineeringService.build_features(prices)

        assert "target" not in features.columns
        assert "future_return" not in features.columns
        assert set(FEATURE_COLUMNS).issubset(set(features.columns))

    def test_aligned_training_matrix_never_contains_nan_rows(self):
        prices = pd.Series(_prices(120))
        horizon = 1
        features_df = SignalFeatureEngineeringService.build_features(prices)[FEATURE_COLUMNS]
        target = prices.pct_change(horizon).shift(-horizon)

        valid_index = features_df.dropna().index.intersection(target.dropna().index)
        aligned_features = features_df.loc[valid_index]
        aligned_target = target.loc[valid_index]

        assert not aligned_features.isna().any().any()
        assert not aligned_target.isna().any()
        # Alignment index harus identik antara X dan y (tidak ada geser).
        assert list(aligned_features.index) == list(aligned_target.index)
