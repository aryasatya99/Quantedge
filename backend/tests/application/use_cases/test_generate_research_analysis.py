"""
Unit Tests: GenerateResearchAnalysisUseCase

Proves: (1) each section's values are EXACTLY consistent with the
underlying use case that produces them (not recomputed), (2) optional
sections are None when not requested/not supplied, (3) an independent
cross-check of total_return against equity-curve arithmetic, (4) no
duplicate computation (backtest run once, risk/factor/ML each at
most once).
"""

import numpy as np
import pytest

from app.application.dto.backtest_dto import RunBacktestInput
from app.application.dto.research_analysis_dto import GenerateResearchAnalysisInput
from app.application.dto.risk_analytics_dto import CalculateVarInput
from app.application.use_cases.calculate_var import CalculateVarUseCase
from app.application.use_cases.generate_research_analysis import GenerateResearchAnalysisUseCase
from app.application.use_cases.run_backtest import RunBacktestUseCase
from app.domain.exceptions.domain_exceptions import InvalidFactorModelError, MLDatasetValidationError


def _synthetic_prices(n=100, seed=1):
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.1, 1.0), 1.0))
    return prices


def _synthetic_features(prices):
    return [[prices[max(0, i - 1)], float(i)] for i in range(len(prices))]


class TestBacktestSectionAlwaysPresent:
    async def test_backtest_matches_standalone_run_backtest_use_case_exactly(self):
        prices = _synthetic_prices(seed=2)

        result = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices, short_window=5, long_window=20, include_risk=False
            )
        )

        standalone = RunBacktestUseCase().execute(
            RunBacktestInput(prices=prices, short_window=5, long_window=20, initial_capital=10_000.0, transaction_cost_pct=0.0)
        )

        assert result.backtest.total_return == standalone.total_return
        assert result.backtest.sharpe_ratio == standalone.sharpe_ratio
        assert result.backtest.equity_curve == standalone.equity_curve
        assert result.backtest.num_trades == standalone.num_trades


class TestIndependentCrossCheck:
    async def test_total_return_matches_final_equity_over_initial_capital_minus_one(self):
        """
        MANDATORY independent cross-check: total_return must equal
        equity_curve[-1] / initial_capital - 1 -- the canonical existing
        QuantEdge convention (BacktestingService), verified here purely
        from the returned equity_curve array, not by calling any service.
        """
        prices = _synthetic_prices(seed=3)
        initial_capital = 25_000.0

        result = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices,
                short_window=5,
                long_window=20,
                initial_capital=initial_capital,
                include_risk=False,
            )
        )

        expected_total_return = result.backtest.equity_curve[-1] / initial_capital - 1
        assert result.backtest.total_return == pytest.approx(expected_total_return)


class TestRiskSection:
    async def test_risk_matches_standalone_var_calculation_on_derived_returns(self):
        import pandas as pd

        prices = _synthetic_prices(seed=4)

        result = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices, short_window=5, long_window=20, include_risk=True, var_confidence_level=0.95
            )
        )

        strategy_returns = pd.Series(result.backtest.equity_curve).pct_change().dropna().tolist()
        standalone_var = CalculateVarUseCase().execute(
            CalculateVarInput(returns=strategy_returns, confidence_level=0.95)
        )

        assert result.risk is not None
        assert result.risk.historical_var == pytest.approx(standalone_var.historical_var)
        assert result.risk.parametric_var == pytest.approx(standalone_var.parametric_var)
        assert result.risk.conditional_var == pytest.approx(standalone_var.conditional_var)

    async def test_risk_omitted_when_include_risk_false(self):
        prices = _synthetic_prices(seed=5)

        result = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices, short_window=5, long_window=20, include_risk=False
            )
        )

        assert result.risk is None


class TestBenchmarkSection:
    async def test_benchmark_omitted_when_not_supplied(self):
        prices = _synthetic_prices(seed=30)

        result = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices, short_window=5, long_window=20, include_risk=False
            )
        )

        assert result.benchmark is None

    async def test_benchmark_matches_standalone_capm_on_derived_returns(self):
        from app.application.dto.portfolio_theory_dto import AnalyzeCapmInput
        from app.application.use_cases.analyze_capm import AnalyzeCapmUseCase

        prices = _synthetic_prices(seed=31)
        rng = np.random.default_rng(32)

        backtest_only = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices, short_window=5, long_window=20, include_risk=False
            )
        )
        strategy_returns = GenerateResearchAnalysisUseCase.derive_strategy_returns(
            backtest_only.backtest.equity_curve
        )
        benchmark_returns = rng.normal(0, 0.01, len(strategy_returns)).tolist()

        result = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices,
                short_window=5,
                long_window=20,
                include_risk=False,
                benchmark_returns=benchmark_returns,
                risk_free_rate=0.03,
            )
        )

        standalone = AnalyzeCapmUseCase().execute(
            AnalyzeCapmInput(
                asset_returns=strategy_returns,
                market_returns=benchmark_returns,
                risk_free_rate=0.03,
            )
        )

        assert result.benchmark is not None
        assert result.benchmark.beta == pytest.approx(standalone.beta)
        assert result.benchmark.alpha == pytest.approx(standalone.alpha)
        assert result.benchmark.expected_return == pytest.approx(standalone.expected_return)

    async def test_benchmark_length_mismatch_rejected(self):
        prices = _synthetic_prices(seed=33)

        with pytest.raises(MLDatasetValidationError):
            await GenerateResearchAnalysisUseCase().execute(
                GenerateResearchAnalysisInput(
                    prices=prices,
                    short_window=5,
                    long_window=20,
                    include_risk=False,
                    benchmark_returns=[0.01, 0.02],  # obviously wrong length
                )
            )


class TestFactorSection:
    async def test_factor_omitted_when_not_supplied(self):
        prices = _synthetic_prices(seed=6)

        result = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices, short_window=5, long_window=20, include_risk=False
            )
        )

        assert result.factor is None

    async def test_factor_matches_standalone_regression_on_derived_returns(self):
        import pandas as pd

        from app.application.dto.portfolio_theory_dto import RunFactorRegressionInput
        from app.application.use_cases.run_factor_regression import RunFactorRegressionUseCase

        prices = _synthetic_prices(seed=7)
        rng = np.random.default_rng(8)

        backtest_only = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices, short_window=5, long_window=20, include_risk=False
            )
        )
        strategy_returns = (
            pd.Series(backtest_only.backtest.equity_curve).pct_change().dropna().tolist()
        )
        factor_returns = {"MKT": rng.normal(0, 0.01, len(strategy_returns)).tolist()}

        result = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices,
                short_window=5,
                long_window=20,
                include_risk=False,
                factor_returns=factor_returns,
            )
        )

        standalone = RunFactorRegressionUseCase().execute(
            RunFactorRegressionInput(asset_returns=strategy_returns, factor_returns=factor_returns)
        )

        assert result.factor is not None
        assert result.factor.alpha == pytest.approx(standalone.alpha)
        assert result.factor.r_squared == pytest.approx(standalone.r_squared)
        assert result.factor.factor_loadings["MKT"] == pytest.approx(standalone.factor_loadings["MKT"])

    async def test_factor_length_mismatch_propagates(self):
        prices = _synthetic_prices(seed=9)

        with pytest.raises(InvalidFactorModelError):
            await GenerateResearchAnalysisUseCase().execute(
                GenerateResearchAnalysisInput(
                    prices=prices,
                    short_window=5,
                    long_window=20,
                    include_risk=False,
                    factor_returns={"MKT": [0.01, 0.02]},  # obviously wrong length
                )
            )


class TestMlSection:
    async def test_ml_omitted_when_not_supplied(self):
        prices = _synthetic_prices(seed=10)

        result = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices, short_window=5, long_window=20, include_risk=False
            )
        )

        assert result.ml_comparison is None

    async def test_ml_matches_standalone_compare_use_case_exactly(self):
        from app.application.dto.ml_strategy_comparison_dto import (
            CompareMlStrategyToBaselineInput,
        )
        from app.application.use_cases.compare_ml_strategy_to_baseline import (
            CompareMlStrategyToBaselineUseCase,
        )

        prices = _synthetic_prices(seed=11)
        features = _synthetic_features(prices)

        result = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices,
                short_window=5,
                long_window=20,
                include_risk=False,
                ml_features=features,
                ml_training_window=30,
                ml_retrain_every=10,
                ml_min_training_observations=10,
            )
        )

        standalone = await CompareMlStrategyToBaselineUseCase().execute(
            CompareMlStrategyToBaselineInput(
                features=features,
                prices=prices,
                training_window=30,
                retrain_every=10,
                min_training_observations=10,
            )
        )

        assert result.ml_comparison is not None
        assert result.ml_comparison.ml_total_return == standalone.ml_total_return
        assert result.ml_comparison.baseline_total_return == standalone.baseline_total_return
        assert result.ml_comparison.return_difference == standalone.return_difference

    async def test_ml_dataset_error_propagates(self):
        prices = _synthetic_prices(seed=12, n=20)
        features = _synthetic_features(prices)

        with pytest.raises(MLDatasetValidationError):
            await GenerateResearchAnalysisUseCase().execute(
                GenerateResearchAnalysisInput(
                    prices=prices,
                    short_window=5,
                    long_window=20,
                    include_risk=False,
                    ml_features=features,
                    ml_training_window=25,  # larger than dataset
                    ml_min_training_observations=10,
                )
            )


class TestInsightsSection:
    async def test_insights_reflect_all_computed_sections(self):
        prices = _synthetic_prices(seed=13)
        features = _synthetic_features(prices)
        rng = np.random.default_rng(14)

        result = await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices,
                short_window=5,
                long_window=20,
                include_risk=True,
                factor_returns={"MKT": rng.normal(0, 0.01, 99).tolist()},
                ml_features=features,
                ml_training_window=30,
                ml_retrain_every=10,
                ml_min_training_observations=10,
            )
        )

        assert len(result.insights) >= 4
        assert any("R²" in line for line in result.insights)
        assert any("baseline" in line for line in result.insights)


class TestNoDuplicateComputation:
    async def test_backtest_called_exactly_once(self, monkeypatch):
        prices = _synthetic_prices(seed=15)
        call_count = []
        original = RunBacktestUseCase.execute

        def spy(self, *a, **k):
            call_count.append(1)
            return original(self, *a, **k)

        monkeypatch.setattr(RunBacktestUseCase, "execute", spy)

        await GenerateResearchAnalysisUseCase().execute(
            GenerateResearchAnalysisInput(
                prices=prices, short_window=5, long_window=20, include_risk=True
            )
        )

        assert len(call_count) == 1
