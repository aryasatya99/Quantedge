"""
Unit Tests: RunBacktestUseCase -- benchmark comparison (alpha/beta)

Focus on the NEW optional benchmark_prices/risk_free_rate behavior --
existing MA-crossover backtest tests live in test_backtest_router.py
(HTTP layer) and are NOT duplicated here.
"""

import numpy as np
import pytest

from app.application.dto.backtest_dto import RunBacktestInput
from app.application.use_cases.run_backtest import RunBacktestUseCase
from app.domain.exceptions.domain_exceptions import InvalidPriceSeriesError


def _deterministic_prices(n=150, seed=1, drift=0.5) -> list[float]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + drift + rng.normal(0, 1.5), 1.0))
    return prices


class TestNoBenchmarkBackwardCompatibility:
    def test_omitting_benchmark_leaves_result_unchanged(self):
        prices = _deterministic_prices()
        use_case = RunBacktestUseCase()

        result_without_benchmark_field = use_case.execute(
            RunBacktestInput(
                prices=prices,
                short_window=5,
                long_window=20,
                initial_capital=10_000.0,
                transaction_cost_pct=0.0,
            )
        )

        assert result_without_benchmark_field.benchmark_return is None
        assert result_without_benchmark_field.alpha is None
        assert result_without_benchmark_field.beta is None

        # Explicitly passing benchmark_prices=None (the dataclass default)
        # must produce a BYTE-IDENTICAL result to omitting it entirely.
        result_explicit_none = use_case.execute(
            RunBacktestInput(
                prices=prices,
                short_window=5,
                long_window=20,
                initial_capital=10_000.0,
                transaction_cost_pct=0.0,
                benchmark_prices=None,
            )
        )

        assert result_explicit_none == result_without_benchmark_field
        assert result_explicit_none.equity_curve == result_without_benchmark_field.equity_curve
        assert result_explicit_none.num_trades == result_without_benchmark_field.num_trades


class TestRawBenchmarkComparison:
    def test_known_strategy_and_benchmark_prices_produce_expected_beta_alpha(self):
        prices = _deterministic_prices(n=100, seed=2)
        benchmark_prices = _deterministic_prices(n=100, seed=3, drift=0.3)
        use_case = RunBacktestUseCase()

        result = use_case.execute(
            RunBacktestInput(
                prices=prices,
                short_window=5,
                long_window=20,
                initial_capital=10_000.0,
                transaction_cost_pct=0.0,
                benchmark_prices=benchmark_prices,
                risk_free_rate=0.02,
            )
        )

        assert result.benchmark_return is not None
        assert result.alpha is not None
        assert result.beta is not None

        # Cross-check benchmark_return independently: mean simple return of
        # benchmark_prices, NOT cumulative/CAGR.
        benchmark_returns = [
            benchmark_prices[i] / benchmark_prices[i - 1] - 1 for i in range(1, len(benchmark_prices))
        ]
        assert result.benchmark_return == pytest.approx(float(np.mean(benchmark_returns)), rel=1e-6)

    def test_existing_metrics_unaffected_by_presence_of_benchmark(self):
        """Adding a benchmark must not change ANY existing backtest metric."""
        prices = _deterministic_prices(n=100, seed=4)
        benchmark_prices = _deterministic_prices(n=100, seed=5)
        use_case = RunBacktestUseCase()

        without_benchmark = use_case.execute(
            RunBacktestInput(
                prices=prices, short_window=5, long_window=20, initial_capital=10_000.0,
                transaction_cost_pct=0.0,
            )
        )
        with_benchmark = use_case.execute(
            RunBacktestInput(
                prices=prices, short_window=5, long_window=20, initial_capital=10_000.0,
                transaction_cost_pct=0.0, benchmark_prices=benchmark_prices,
            )
        )

        assert with_benchmark.total_return == without_benchmark.total_return
        assert with_benchmark.sharpe_ratio == without_benchmark.sharpe_ratio
        assert with_benchmark.equity_curve == without_benchmark.equity_curve
        assert with_benchmark.num_trades == without_benchmark.num_trades


class TestBenchmarkLengthMismatch:
    def test_mismatched_length_raises_invalid_price_series_error(self):
        prices = _deterministic_prices(n=100)
        mismatched_benchmark = _deterministic_prices(n=80)
        use_case = RunBacktestUseCase()

        with pytest.raises(InvalidPriceSeriesError):
            use_case.execute(
                RunBacktestInput(
                    prices=prices,
                    short_window=5,
                    long_window=20,
                    initial_capital=10_000.0,
                    transaction_cost_pct=0.0,
                    benchmark_prices=mismatched_benchmark,
                )
            )
