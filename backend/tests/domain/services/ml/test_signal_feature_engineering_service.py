"""
Unit Tests: SignalFeatureEngineeringService
"""

import numpy as np
import pandas as pd
import pytest

from app.domain.services.indicators.technical_indicators_service import TechnicalIndicatorsService
from app.domain.services.ml.signal_feature_engineering_service import (
    FEATURE_COLUMNS,
    SignalFeatureEngineeringService,
)


def _uptrend_prices(n=150) -> pd.Series:
    return pd.Series([100.0 + i * 0.3 for i in range(n)])


class TestBuildFeatures:
    def test_returns_all_expected_columns(self):
        features = SignalFeatureEngineeringService.build_features(_uptrend_prices())
        for column in FEATURE_COLUMNS:
            assert column in features.columns

    def test_sma_ratio_matches_shared_technical_indicators_service(self):
        prices = _uptrend_prices()
        features = SignalFeatureEngineeringService.build_features(prices)

        expected_sma_20 = TechnicalIndicatorsService.sma(prices, 20)
        expected_ratio = prices / expected_sma_20 - 1

        pd.testing.assert_series_equal(
            features["sma_20_ratio"], expected_ratio, check_names=False
        )

    def test_rsi_matches_shared_technical_indicators_service(self):
        prices = _uptrend_prices()
        features = SignalFeatureEngineeringService.build_features(prices)
        expected_rsi = TechnicalIndicatorsService.rsi(prices, 14)

        pd.testing.assert_series_equal(features["rsi_14"], expected_rsi, check_names=False)

    def test_momentum_reflects_price_change_over_window(self):
        prices = _uptrend_prices()
        features = SignalFeatureEngineeringService.build_features(prices)

        expected_momentum_5d = prices.pct_change(5)
        pd.testing.assert_series_equal(
            features["momentum_5d"], expected_momentum_5d, check_names=False
        )

    def test_feature_at_index_i_only_uses_data_up_to_i(self):
        """No-leakage: recomputing features on a truncated series must match the prefix of the full computation."""
        prices = _uptrend_prices(100)
        full_features = SignalFeatureEngineeringService.build_features(prices)

        truncated = prices.iloc[:60]
        truncated_features = SignalFeatureEngineeringService.build_features(truncated)

        pd.testing.assert_series_equal(
            full_features["sma_20_ratio"].iloc[:60],
            truncated_features["sma_20_ratio"],
            check_names=False,
        )
        pd.testing.assert_series_equal(
            full_features["rsi_14"].iloc[:60], truncated_features["rsi_14"], check_names=False
        )


class TestBuildTarget:
    def test_target_is_shifted_forward_not_current_bar(self):
        prices = pd.Series([100.0, 105.0, 95.0, 110.0])
        target = SignalFeatureEngineeringService.build_target(prices, horizon=1)

        # target[0] harus mencerminkan apakah harga NAIK dari t=0 ke t=1 (105 > 100 -> up),
        # BUKAN return di bar 0 itu sendiri.
        assert target.iloc[0] == 1.0
        assert target.iloc[1] == 0.0  # 95 < 105 -> down
        assert target.iloc[2] == 1.0  # 110 > 95 -> up

    def test_last_row_is_nan_no_future_data_available(self):
        prices = _uptrend_prices(50)
        target = SignalFeatureEngineeringService.build_target(prices, horizon=1)
        assert np.isnan(target.iloc[-1])

    def test_horizon_controls_how_far_ahead_target_looks(self):
        prices = pd.Series([100.0, 90.0, 80.0, 200.0])
        target_h1 = SignalFeatureEngineeringService.build_target(prices, horizon=1)
        target_h2 = SignalFeatureEngineeringService.build_target(prices, horizon=2)

        assert target_h1.iloc[0] == 0.0  # 90 < 100
        assert target_h2.iloc[0] == 0.0  # 80 < 100
        assert target_h1.iloc[1] == 0.0  # 80 < 90
        assert target_h2.iloc[1] == 1.0  # 200 > 90
