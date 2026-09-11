"""
Unit Tests: TechnicalIndicatorsService
"""

import pandas as pd
import pytest

from app.domain.services.indicators.technical_indicators_service import (
    TechnicalIndicatorsService,
)


class TestSMA:
    def test_sma_matches_manual_rolling_mean(self):
        prices = pd.Series([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], dtype=float)

        result = TechnicalIndicatorsService.sma(prices, 3)

        assert result.iloc[2] == pytest.approx(2.0)
        assert result.iloc[-1] == pytest.approx(9.0)

    def test_sma_has_nan_before_window_fills(self):
        prices = pd.Series([1.0, 2.0, 3.0])

        result = TechnicalIndicatorsService.sma(prices, 3)

        assert pd.isna(result.iloc[0])
        assert pd.isna(result.iloc[1])
        assert not pd.isna(result.iloc[2])


class TestEMA:
    def test_ema_first_value_equals_price(self):
        prices = pd.Series([10.0, 12.0, 14.0, 16.0])

        result = TechnicalIndicatorsService.ema(prices, 3)

        assert result.iloc[0] == pytest.approx(10.0)

    def test_ema_reacts_faster_than_sma_to_recent_change(self):
        prices = pd.Series([10.0] * 10 + [20.0] * 3)

        ema = TechnicalIndicatorsService.ema(prices, 5)
        sma = TechnicalIndicatorsService.sma(prices, 5)

        assert ema.iloc[-1] > sma.iloc[-1]


class TestRSI:
    def test_rsi_is_100_when_always_gaining(self):
        prices = pd.Series([float(i) for i in range(1, 30)])

        result = TechnicalIndicatorsService.rsi(prices, 14)

        assert result.iloc[-1] == pytest.approx(100.0)

    def test_rsi_is_0_when_always_losing(self):
        prices = pd.Series([float(i) for i in range(30, 1, -1)])

        result = TechnicalIndicatorsService.rsi(prices, 14)

        assert result.iloc[-1] == pytest.approx(0.0)

    def test_rsi_stays_within_0_and_100(self):
        prices = pd.Series([10, 12, 11, 13, 9, 15, 8, 16, 7, 17, 6, 18, 20, 19, 21] * 3, dtype=float)

        result = TechnicalIndicatorsService.rsi(prices, 14).dropna()

        assert (result >= 0).all()
        assert (result <= 100).all()
