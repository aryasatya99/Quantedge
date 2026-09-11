"""
Unit Tests: RiskAnalyticsService

Menguji korektnya perhitungan Historical VaR, Parametric VaR, dan
Conditional VaR (CVaR), termasuk properti matematis fundamental
(CVaR harus selalu >= VaR).
"""

import numpy as np
import pytest

from app.domain.services.risk_analytics_service import RiskAnalyticsService


@pytest.fixture
def normal_returns() -> list[float]:
    """Return sintetis dari distribusi normal dengan parameter diketahui."""
    np.random.seed(42)
    return np.random.normal(loc=0.0005, scale=0.02, size=1000).tolist()


class TestHistoricalVar:
    def test_historical_var_is_non_negative(self, normal_returns):
        var = RiskAnalyticsService.historical_var(normal_returns, confidence_level=0.95)
        assert var >= 0

    def test_higher_confidence_level_gives_higher_var(self, normal_returns):
        """VaR pada confidence level lebih tinggi (99%) harus >= VaR 95%."""
        var_95 = RiskAnalyticsService.historical_var(normal_returns, confidence_level=0.95)
        var_99 = RiskAnalyticsService.historical_var(normal_returns, confidence_level=0.99)
        assert var_99 >= var_95


class TestParametricVar:
    def test_parametric_var_matches_theoretical_value(self, normal_returns):
        """
        Untuk data yang benar-benar normal, parametric VaR harus mendekati
        rumus teoritis: -(mean + z*std) untuk z pada confidence level terkait.
        """
        mean = np.mean(normal_returns)
        std = np.std(normal_returns, ddof=1)
        z_95 = -1.6448536269514722  # z-score teoritis untuk 95%
        expected_var = abs(mean + z_95 * std)

        actual_var = RiskAnalyticsService.parametric_var(normal_returns, confidence_level=0.95)
        assert actual_var == pytest.approx(expected_var, abs=1e-6)


class TestConditionalVar:
    def test_cvar_is_greater_than_or_equal_to_var(self, normal_returns):
        """
        Properti matematis fundamental: CVaR (rata-rata kerugian di ekor)
        HARUS selalu >= VaR (titik potong persentil), karena CVaR mengukur
        kerugian yang LEBIH PARAH dari VaR.
        """
        var = RiskAnalyticsService.historical_var(normal_returns, confidence_level=0.95)
        cvar = RiskAnalyticsService.conditional_var(normal_returns, confidence_level=0.95)
        assert cvar >= var


class TestVarHorizonScaling:
    def test_scaling_follows_square_root_of_time_rule(self):
        daily_var = 0.02
        scaled_var = RiskAnalyticsService.scale_var_to_horizon(daily_var, horizon_days=10)
        expected = daily_var * (10 ** 0.5)
        assert scaled_var == pytest.approx(expected, abs=1e-10)

    def test_one_day_horizon_returns_same_value(self):
        """Scaling ke horizon 1 hari harus mengembalikan nilai yang sama (sqrt(1)=1)."""
        daily_var = 0.025
        scaled_var = RiskAnalyticsService.scale_var_to_horizon(daily_var, horizon_days=1)
        assert scaled_var == pytest.approx(daily_var, abs=1e-10)
