"""
Unit Tests: StrategyComparisonService

Pure arithmetic diffing of two already-computed backtest metrics --
no new P&L/risk formulas. Expected values hand-calculated in comments.
"""

import pytest

from app.domain.services.strategy_comparison_service import (
    ComparableBacktestMetrics,
    StrategyComparisonService,
)


def _metrics(**overrides) -> ComparableBacktestMetrics:
    defaults = dict(
        total_return=0.10,
        annualized_return=0.12,
        annualized_volatility=0.15,
        sharpe_ratio=0.8,
        max_drawdown=0.05,
        num_trades=4,
        win_rate=0.5,
    )
    defaults.update(overrides)
    return ComparableBacktestMetrics(**defaults)


class TestCompareArithmetic:
    def test_ml_beats_baseline(self):
        ml = _metrics(total_return=0.20, sharpe_ratio=1.5, max_drawdown=0.03)
        baseline = _metrics(total_return=0.05, sharpe_ratio=0.3, max_drawdown=0.08)

        result = StrategyComparisonService.compare(ml, baseline)

        assert result.ml_outperformed is True
        assert result.return_difference == pytest.approx(0.15)
        assert result.sharpe_difference == pytest.approx(1.2)
        assert result.drawdown_difference == pytest.approx(0.03 - 0.08)

    def test_baseline_beats_ml(self):
        ml = _metrics(total_return=0.02)
        baseline = _metrics(total_return=0.10)

        result = StrategyComparisonService.compare(ml, baseline)

        assert result.ml_outperformed is False
        assert result.return_difference == pytest.approx(-0.08)

    def test_equal_performance(self):
        ml = _metrics(total_return=0.10)
        baseline = _metrics(total_return=0.10)

        result = StrategyComparisonService.compare(ml, baseline)

        assert result.ml_outperformed is False  # strict >, not >=
        assert result.return_difference == pytest.approx(0.0)

    def test_negative_performance_both_sides(self):
        ml = _metrics(total_return=-0.10, sharpe_ratio=-0.5)
        baseline = _metrics(total_return=-0.20, sharpe_ratio=-1.0)

        result = StrategyComparisonService.compare(ml, baseline)

        assert result.ml_outperformed is True
        assert result.return_difference == pytest.approx(0.10)
        assert result.sharpe_difference == pytest.approx(0.5)

    def test_zero_return_both_sides(self):
        ml = _metrics(total_return=0.0)
        baseline = _metrics(total_return=0.0)

        result = StrategyComparisonService.compare(ml, baseline)

        assert result.return_difference == 0.0
        assert result.ml_outperformed is False

    def test_identical_strategies_all_differences_zero(self):
        ml = _metrics()
        baseline = _metrics()

        result = StrategyComparisonService.compare(ml, baseline)

        assert result.return_difference == 0.0
        assert result.volatility_difference == 0.0
        assert result.sharpe_difference == 0.0
        assert result.drawdown_difference == 0.0
        assert result.ml_outperformed is False

    def test_deterministic(self):
        ml = _metrics(total_return=0.20)
        baseline = _metrics(total_return=0.05)

        result_a = StrategyComparisonService.compare(ml, baseline)
        result_b = StrategyComparisonService.compare(ml, baseline)

        assert result_a == result_b

    def test_trade_counts_and_win_rates_passed_through_unchanged(self):
        ml = _metrics(num_trades=7, win_rate=0.6)
        baseline = _metrics(num_trades=1, win_rate=0.0)

        result = StrategyComparisonService.compare(ml, baseline)

        assert result.ml_num_trades == 7
        assert result.baseline_num_trades == 1
        assert result.ml_win_rate == 0.6
        assert result.baseline_win_rate == 0.0

    def test_annualized_return_passed_through_not_recomputed(self):
        ml = _metrics(annualized_return=0.33)
        baseline = _metrics(annualized_return=0.11)

        result = StrategyComparisonService.compare(ml, baseline)

        assert result.ml_annualized_return == 0.33
        assert result.baseline_annualized_return == 0.11
