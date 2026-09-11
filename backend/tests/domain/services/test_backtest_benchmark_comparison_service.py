"""
Unit Tests: BacktestBenchmarkComparisonService

Membuktikan alpha/beta backtest-vs-benchmark 100% konsisten dengan
CAPMService.analyze() (TIDAK ADA rumus beta/alpha kedua) -- nilai
diverifikasi independen lewat numpy langsung, bukan cuma memanggil
CAPMService lagi dan membandingkan hasilnya dengan dirinya sendiri.
"""

import numpy as np
import pytest

from app.domain.services.backtest_benchmark_comparison_service import (
    MIN_ALIGNED_OBSERVATIONS,
    BacktestBenchmarkComparisonService,
)
from app.domain.services.capm_service import CAPMService


def _expected_beta_alpha(strategy_returns, benchmark_returns, risk_free_rate):
    """Reproduksi independen (bukan lewat CAPMService) untuk memverifikasi konsistensi."""
    cov_matrix = np.cov(np.array(strategy_returns), np.array(benchmark_returns), ddof=1)
    beta = cov_matrix[0, 1] / cov_matrix[1, 1]
    market_mean = float(np.mean(benchmark_returns))
    expected_return = risk_free_rate + beta * (market_mean - risk_free_rate)
    alpha = float(np.mean(strategy_returns)) - expected_return
    return beta, alpha


class TestCompareKnownValues:
    def test_alpha_beta_match_independent_computation(self):
        strategy_returns = [0.01, 0.02, -0.01, 0.015, -0.005, 0.02, 0.008, -0.012, 0.018, 0.005]
        benchmark_returns = [0.008, 0.015, -0.008, 0.012, -0.004, 0.016, 0.006, -0.009, 0.014, 0.004]
        risk_free_rate = 0.02

        result = BacktestBenchmarkComparisonService.compare(
            strategy_returns=strategy_returns,
            benchmark_returns=benchmark_returns,
            risk_free_rate=risk_free_rate,
        )

        expected_beta, expected_alpha = _expected_beta_alpha(
            strategy_returns, benchmark_returns, risk_free_rate
        )

        assert result is not None
        assert result.beta == pytest.approx(expected_beta)
        assert result.alpha == pytest.approx(expected_alpha)
        assert result.benchmark_return == pytest.approx(float(np.mean(benchmark_returns)))

    def test_matches_capm_service_directly(self):
        """Same series fed to CAPMService.analyze() directly must give byte-identical beta/alpha."""
        strategy_returns = [0.01, 0.02, -0.01, 0.015, -0.005, 0.02, 0.008, -0.012, 0.018, 0.005]
        benchmark_returns = [0.008, 0.015, -0.008, 0.012, -0.004, 0.016, 0.006, -0.009, 0.014, 0.004]
        risk_free_rate = 0.02

        result = BacktestBenchmarkComparisonService.compare(
            strategy_returns=strategy_returns,
            benchmark_returns=benchmark_returns,
            risk_free_rate=risk_free_rate,
        )
        capm_result = CAPMService.analyze(
            asset_returns=strategy_returns,
            market_returns=benchmark_returns,
            risk_free_rate=risk_free_rate,
        )

        assert result.beta == capm_result.beta
        assert result.alpha == capm_result.alpha

    def test_benchmark_return_is_mean_per_period_not_cumulative_or_cagr(self):
        """
        benchmark_return must be the simple per-period mean, NOT cumulative
        product (which would be a much larger/different number here).
        """
        benchmark_returns = [0.10, 0.10, 0.10]  # cumulative would be ~33.1%, mean is 10%
        result = BacktestBenchmarkComparisonService.compare(
            strategy_returns=[0.05, 0.05, 0.05],
            benchmark_returns=benchmark_returns,
            risk_free_rate=0.0,
        )
        assert result.benchmark_return == pytest.approx(0.10)


class TestInsufficientObservations:
    def test_returns_none_when_below_minimum_aligned_observations(self):
        result = BacktestBenchmarkComparisonService.compare(
            strategy_returns=[0.01],
            benchmark_returns=[0.01],
            risk_free_rate=0.02,
        )
        assert result is None
        assert MIN_ALIGNED_OBSERVATIONS == 2

    def test_returns_none_for_empty_series(self):
        result = BacktestBenchmarkComparisonService.compare(
            strategy_returns=[], benchmark_returns=[], risk_free_rate=0.02
        )
        assert result is None


class TestDefensiveTruncation:
    def test_truncates_to_shorter_series_length(self):
        """
        Callers are expected to pre-align to equal length; this is a
        defensive fallback only, not the primary alignment mechanism.
        """
        result = BacktestBenchmarkComparisonService.compare(
            strategy_returns=[0.01, 0.02, 0.03, 0.04],
            benchmark_returns=[0.01, 0.02],
            risk_free_rate=0.0,
        )
        assert result is not None  # 2 observations after truncation, meets minimum
