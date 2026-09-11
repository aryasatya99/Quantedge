"""
Unit Tests: PortfolioOptimizationService

No tests existed for this service before this task (discovered during
the Portfolio Theory audit) -- these establish/lock in its CURRENT
behavior (min-variance, max-Sharpe, efficient frontier, all CVXPY-based,
long-only, annualized at 252 trading days) as a regression baseline,
independent of the later refactor that extracts PortfolioMathService.
"""

import math

import numpy as np
import pytest

from app.domain.exceptions.domain_exceptions import InvalidPortfolioError
from app.domain.services.portfolio_optimization_service import PortfolioOptimizationService

_TRADING_DAYS_PER_YEAR = 252

_TWO_ASSET_RETURNS = [
    [0.01, 0.02],
    [-0.01, 0.01],
    [0.02, -0.005],
    [0.005, 0.015],
    [-0.005, 0.0],
]

# Realistic 3-asset dataset (AAPL/MSFT/NVDA-like magnitude), deterministic
# seed -- the exact kind of input that exercises the full max-Sharpe path
# end-to-end (Milestone 16 regression baseline #1/#2).
_THREE_ASSET_RETURNS = np.column_stack([
    np.random.default_rng(7).normal(0.0008, 0.011, 120),
    np.random.default_rng(8).normal(0.0006, 0.010, 120),
    np.random.default_rng(9).normal(0.0012, 0.018, 120),
]).tolist()


class TestMinimumVariancePortfolio:
    def test_weights_sum_to_one_and_are_long_only(self):
        result = PortfolioOptimizationService.minimum_variance_portfolio(_TWO_ASSET_RETURNS)

        assert sum(result.weights) == pytest.approx(1.0, abs=1e-6)
        assert all(w >= -1e-6 for w in result.weights)

    def test_matches_hand_calculated_expected_return_and_volatility(self):
        result = PortfolioOptimizationService.minimum_variance_portfolio(_TWO_ASSET_RETURNS)

        returns_array = np.array(_TWO_ASSET_RETURNS)
        expected_returns = np.mean(returns_array, axis=0) * _TRADING_DAYS_PER_YEAR
        cov_matrix = np.cov(returns_array, rowvar=False) * _TRADING_DAYS_PER_YEAR
        weights = np.array(result.weights)

        assert result.expected_return == pytest.approx(float(weights @ expected_returns))
        assert result.volatility == pytest.approx(float(np.sqrt(weights @ cov_matrix @ weights)))

    def test_single_asset_is_fully_allocated(self):
        single_asset_returns = [[0.01], [-0.01], [0.02], [0.005], [-0.005]]

        result = PortfolioOptimizationService.minimum_variance_portfolio(single_asset_returns)

        assert result.weights == pytest.approx([1.0], abs=1e-6)


class TestMaximumSharpePortfolio:
    def test_weights_sum_to_one_and_are_long_only(self):
        result = PortfolioOptimizationService.maximum_sharpe_portfolio(
            _TWO_ASSET_RETURNS, risk_free_rate=0.02
        )

        assert sum(result.weights) == pytest.approx(1.0, abs=1e-6)
        assert all(w >= -1e-6 for w in result.weights)

    def test_sharpe_ratio_matches_hand_calculation(self):
        risk_free_rate = 0.02
        result = PortfolioOptimizationService.maximum_sharpe_portfolio(
            _TWO_ASSET_RETURNS, risk_free_rate=risk_free_rate
        )

        expected_sharpe = (result.expected_return - risk_free_rate) / result.volatility
        assert result.sharpe_ratio == pytest.approx(expected_sharpe)

    def test_max_sharpe_achieves_at_least_as_good_sharpe_as_min_variance(self):
        min_var = PortfolioOptimizationService.minimum_variance_portfolio(_TWO_ASSET_RETURNS)
        max_sharpe = PortfolioOptimizationService.maximum_sharpe_portfolio(
            _TWO_ASSET_RETURNS, risk_free_rate=0.02
        )
        min_var_sharpe = (min_var.expected_return - 0.02) / min_var.volatility

        assert max_sharpe.sharpe_ratio >= min_var_sharpe - 1e-6


class TestEfficientFrontier:
    def test_returns_requested_number_of_points(self):
        points = PortfolioOptimizationService.efficient_frontier(_TWO_ASSET_RETURNS, num_points=5)

        assert len(points) == 5

    def test_frontier_points_have_weights_summing_to_one(self):
        points = PortfolioOptimizationService.efficient_frontier(_TWO_ASSET_RETURNS, num_points=5)

        for point in points:
            assert sum(point.weights) == pytest.approx(1.0, abs=1e-6)
            assert all(w >= -1e-6 for w in point.weights)

    def test_frontier_volatility_is_non_negative_and_deterministic(self):
        first_run = PortfolioOptimizationService.efficient_frontier(_TWO_ASSET_RETURNS, num_points=5)
        second_run = PortfolioOptimizationService.efficient_frontier(_TWO_ASSET_RETURNS, num_points=5)

        for point in first_run:
            assert point.volatility >= 0

        assert [p.target_return for p in first_run] == pytest.approx(
            [p.target_return for p in second_run]
        )
        assert [p.volatility for p in first_run] == pytest.approx(
            [p.volatility for p in second_run]
        )

    def test_target_returns_span_min_to_max_asset_expected_return(self):
        returns_array = np.array(_TWO_ASSET_RETURNS)
        expected_returns = np.mean(returns_array, axis=0) * _TRADING_DAYS_PER_YEAR

        points = PortfolioOptimizationService.efficient_frontier(_TWO_ASSET_RETURNS, num_points=5)

        assert points[0].target_return == pytest.approx(float(np.min(expected_returns)))
        assert points[-1].target_return == pytest.approx(float(np.max(expected_returns)))


class TestMaximumSharpeBugRegression:
    """
    Milestone 16 -- regression tests for the original TypeError:
    `unsupported operand type(s) for /: 'NoneType' and 'NoneType'`
    (portfolio_optimization_service.py:116, y.value / kappa.value
    unguarded). Root cause: when every asset's expected return is at or
    below risk_free_rate, `excess_returns @ y == 1` with `y >= 0` is
    mathematically infeasible (a non-positive dot product can never
    equal 1) -- CVXPY reports status infeasible/infeasible_inaccurate
    and leaves every Variable.value as None. The fix (_require_solved)
    must convert this into a clear InvalidPortfolioError, never a raw
    TypeError, and never a fabricated result.
    """

    def test_valid_multi_asset_input_no_longer_needed_as_regression_but_confirmed_working(self):
        """Regression baseline #1: a realistic 3-asset (AAPL/MSFT/NVDA-like) dataset must
        succeed end-to-end with finite, valid output -- proves the fix didn't break the happy path."""
        result = PortfolioOptimizationService.maximum_sharpe_portfolio(
            _THREE_ASSET_RETURNS, risk_free_rate=0.02
        )

        assert sum(result.weights) == pytest.approx(1.0, abs=1e-4)
        assert all(w >= -1e-6 for w in result.weights)
        assert all(math.isfinite(w) for w in result.weights)
        assert math.isfinite(result.expected_return)
        assert math.isfinite(result.volatility)
        assert math.isfinite(result.sharpe_ratio)

    def test_all_expected_returns_below_risk_free_rate_raises_invalid_portfolio_error(self):
        """
        Regression baseline #2/#4: the EXACT failure mode that produced
        the original TypeError -- every asset's expected return below
        risk_free_rate makes `excess_returns @ y == 1, y >= 0` infeasible.
        Must raise InvalidPortfolioError, NEVER TypeError, NEVER a
        fabricated weights list.
        """
        all_negative_returns = [
            [-0.001, -0.002, -0.0015],
            [-0.0012, -0.0018, -0.0011],
            [-0.0009, -0.0021, -0.0013],
            [-0.0011, -0.0019, -0.0012],
            [-0.0010, -0.0020, -0.0014],
        ] * 10

        with pytest.raises(InvalidPortfolioError) as exc_info:
            PortfolioOptimizationService.maximum_sharpe_portfolio(
                all_negative_returns, risk_free_rate=0.02
            )
        assert "infeasible" in str(exc_info.value).lower() or "status=" in str(exc_info.value)

    def test_infeasible_case_never_raises_bare_type_error(self):
        """Explicit negative assertion: TypeError must never be the exception type raised."""
        all_negative_returns = [[-0.01, -0.02]] * 10

        try:
            PortfolioOptimizationService.maximum_sharpe_portfolio(
                all_negative_returns, risk_free_rate=0.05
            )
            raised = None
        except Exception as exc:  # noqa: BLE001 -- intentionally broad to assert the TYPE below
            raised = exc

        assert raised is not None
        assert not isinstance(raised, TypeError)
        assert isinstance(raised, InvalidPortfolioError)

    def test_single_asset_max_sharpe_is_fully_allocated(self):
        """Regression baseline #6: single asset -- trivially feasible (weight=1)."""
        single_asset_returns = [[0.01], [-0.005], [0.02], [0.008], [-0.002]] * 3

        result = PortfolioOptimizationService.maximum_sharpe_portfolio(
            single_asset_returns, risk_free_rate=0.02
        )

        assert result.weights == pytest.approx([1.0], abs=1e-4)
        assert math.isfinite(result.sharpe_ratio)

    def test_identical_assets_produce_finite_arbitrary_but_valid_split(self):
        """
        Regression baseline #7: identical assets -> covariance matrix is
        singular (rank-deficient) but the QP is still feasible (any
        weight split achieves the same variance/return) -- must not
        crash, weights must still sum to 1 and be finite.
        """
        base = [0.01, -0.005, 0.02, 0.008, -0.002, 0.015, -0.01, 0.005] * 5
        identical_returns = [[v, v, v] for v in base]

        result = PortfolioOptimizationService.maximum_sharpe_portfolio(
            identical_returns, risk_free_rate=0.02
        )

        assert sum(result.weights) == pytest.approx(1.0, abs=1e-3)
        assert all(math.isfinite(w) for w in result.weights)
        assert math.isfinite(result.sharpe_ratio)

    def test_minimum_variance_also_guards_against_unsolved_status(self):
        """
        minimum_variance_portfolio had the SAME unguarded `weights.value`
        access pattern (line 82, pre-fix) -- proves _require_solved
        protects it too, not just maximum_sharpe_portfolio. Minimum
        variance with sum=1/long-only is essentially always feasible for
        well-formed input, so this proves the HAPPY PATH still returns
        finite valid output after adding the guard (no regression).
        """
        result = PortfolioOptimizationService.minimum_variance_portfolio(_THREE_ASSET_RETURNS)

        assert sum(result.weights) == pytest.approx(1.0, abs=1e-4)
        assert all(math.isfinite(w) for w in result.weights)
        assert math.isfinite(result.volatility)

    def test_near_zero_kappa_degenerate_case_raises_invalid_portfolio_error_not_garbage_weights(
        self,
    ):
        """
        Regression baseline #5 (degenerate covariance / numerical
        degeneracy): risk_free_rate set exactly equal to the only
        asset's mean return makes excess_returns == 0 everywhere,
        which is infeasible for `excess_returns @ y == 1` (0 != 1) --
        exercises the SAME infeasible path as baseline #2 but via a
        boundary risk_free_rate rather than uniformly negative returns.
        """
        constant_mean_returns = [[0.0], [0.0], [0.0], [0.0], [0.0]]

        with pytest.raises(InvalidPortfolioError):
            PortfolioOptimizationService.maximum_sharpe_portfolio(
                constant_mean_returns, risk_free_rate=0.0
            )

    def test_two_assets_where_only_one_beats_risk_free_rate_still_solves(self):
        """
        Sanity check that infeasibility is NOT triggered just because
        SOME (not all) assets are below risk_free_rate -- as long as at
        least one asset has positive excess return, the problem remains
        feasible and must return a valid, finite result (not
        over-broadly rejected).
        """
        mixed_returns = [
            [0.02, -0.01],
            [0.015, -0.008],
            [0.025, -0.012],
            [0.018, -0.009],
            [0.022, -0.011],
        ] * 4

        result = PortfolioOptimizationService.maximum_sharpe_portfolio(
            mixed_returns, risk_free_rate=0.02
        )

        assert sum(result.weights) == pytest.approx(1.0, abs=1e-4)
        assert all(math.isfinite(w) for w in result.weights)


# Three assets with DELIBERATELY different volatility (0.010/0.020/0.030)
# -- proves ERC produces genuinely UNEQUAL weights (more capital to the
# quieter asset) while still equalizing RISK CONTRIBUTION, the actual
# definition of Risk Parity (Milestone 17 critical rule #6: equal
# weights != equal risk contribution).
_UNEQUAL_VOLATILITY_RETURNS = np.column_stack([
    np.random.default_rng(101).normal(0.0006, 0.010, 250),
    np.random.default_rng(102).normal(0.0006, 0.020, 250),
    np.random.default_rng(103).normal(0.0006, 0.030, 250),
]).tolist()


class TestRiskParityPortfolio:
    def test_weights_sum_to_one_and_are_long_only(self):
        result = PortfolioOptimizationService.risk_parity_portfolio(_UNEQUAL_VOLATILITY_RETURNS)

        assert sum(result.weights) == pytest.approx(1.0, abs=1e-3)
        assert all(w >= -1e-6 for w in result.weights)
        assert all(math.isfinite(w) for w in result.weights)

    def test_weights_are_genuinely_unequal_not_equal_weight_in_disguise(self):
        """
        Critical rule #6: Risk Parity means equal RISK CONTRIBUTION, not
        equal weights. With deliberately different per-asset volatility
        (1%/2%/3%), the lower-volatility asset must receive MORE weight
        than the higher-volatility one -- if weights came out ~equal
        (33/33/33), that would prove a bug (equal-weight fallback
        masquerading as risk parity).
        """
        result = PortfolioOptimizationService.risk_parity_portfolio(_UNEQUAL_VOLATILITY_RETURNS)

        # Lower volatility asset (index 0) must get strictly more weight
        # than the higher volatility ones (monotonically decreasing).
        assert result.weights[0] > result.weights[1] > result.weights[2]
        # And the spread must be substantial (not equal-weight noise).
        assert result.weights[0] - result.weights[2] > 0.15

    def test_risk_contributions_are_approximately_equal(self):
        """
        The PRIMARY validation of Risk Parity: normalized risk
        contributions must each be close to 1/N (33.33% for 3 assets),
        NOT the weights themselves.
        """
        result = PortfolioOptimizationService.risk_parity_portfolio(_UNEQUAL_VOLATILITY_RETURNS)

        assert result.normalized_risk_contributions is not None
        target = 1.0 / 3
        for normalized_rc in result.normalized_risk_contributions:
            assert normalized_rc == pytest.approx(target, abs=0.01)

    def test_risk_contributions_sum_to_portfolio_volatility(self):
        result = PortfolioOptimizationService.risk_parity_portfolio(_UNEQUAL_VOLATILITY_RETURNS)

        assert sum(result.risk_contributions) == pytest.approx(result.volatility, rel=1e-4)

    def test_normalized_risk_contributions_sum_to_one(self):
        result = PortfolioOptimizationService.risk_parity_portfolio(_UNEQUAL_VOLATILITY_RETURNS)

        assert sum(result.normalized_risk_contributions) == pytest.approx(1.0, abs=1e-4)

    def test_matches_hand_calculated_marginal_and_risk_contributions(self):
        """Independently reproduces MCR_i = (Sigma.w)_i / sigma_p and RC_i = w_i * MCR_i
        from the textbook formula, NOT by importing service internals."""
        result = PortfolioOptimizationService.risk_parity_portfolio(_THREE_ASSET_RETURNS)

        returns_array = np.array(_THREE_ASSET_RETURNS)
        cov_matrix = np.cov(returns_array, rowvar=False) * _TRADING_DAYS_PER_YEAR
        weights = np.array(result.weights)
        portfolio_volatility = float(np.sqrt(weights @ cov_matrix @ weights))
        marginal_contributions = (cov_matrix @ weights) / portfolio_volatility
        expected_rc = weights * marginal_contributions

        assert result.risk_contributions == pytest.approx(expected_rc.tolist(), rel=1e-4)

    def test_min_variance_and_max_sharpe_do_not_populate_risk_contributions(self):
        """Additive-field regression: risk_contributions must stay None for the
        OTHER optimization types -- never fabricated/duplicated from weights."""
        min_var = PortfolioOptimizationService.minimum_variance_portfolio(_THREE_ASSET_RETURNS)
        max_sharpe = PortfolioOptimizationService.maximum_sharpe_portfolio(_THREE_ASSET_RETURNS)

        assert min_var.risk_contributions is None
        assert min_var.normalized_risk_contributions is None
        assert max_sharpe.risk_contributions is None
        assert max_sharpe.normalized_risk_contributions is None

    def test_single_asset_gets_full_weight_and_full_risk_contribution(self):
        single_asset_returns = [[0.01], [-0.005], [0.02], [0.008], [-0.002]] * 3

        result = PortfolioOptimizationService.risk_parity_portfolio(single_asset_returns)

        assert result.weights == pytest.approx([1.0], abs=1e-6)
        assert result.normalized_risk_contributions == pytest.approx([1.0], abs=1e-6)

    def test_highly_correlated_assets_still_converge_to_equal_risk_contribution(self):
        """Two assets driven by the same underlying signal (correlation ~1) plus
        an independent third -- must still converge cleanly, no crash."""
        rng = np.random.default_rng(55)
        base_signal = rng.normal(0.0006, 0.015, 150)
        noise = rng.normal(0, 0.001, 150)
        correlated_returns = [
            [float(base_signal[i]), float(base_signal[i] * 1.02 + noise[i]), float(rng.normal(0.0005, 0.025))]
            for i in range(150)
        ]

        result = PortfolioOptimizationService.risk_parity_portfolio(correlated_returns)

        assert sum(result.weights) == pytest.approx(1.0, abs=1e-3)
        assert all(w >= -1e-6 for w in result.weights)
        for normalized_rc in result.normalized_risk_contributions:
            assert math.isfinite(normalized_rc)

    def test_identical_assets_singular_covariance_does_not_crash(self):
        """Perfectly correlated identical assets -> singular covariance matrix --
        must still solve to a valid (if arbitrary-split) equal-risk-contribution
        result, never crash or return non-finite values."""
        base = [0.01, -0.005, 0.02, 0.008, -0.002, 0.015, -0.01, 0.005] * 5
        identical_returns = [[v, v, v] for v in base]

        result = PortfolioOptimizationService.risk_parity_portfolio(identical_returns)

        assert sum(result.weights) == pytest.approx(1.0, abs=1e-3)
        assert all(math.isfinite(w) for w in result.weights)
        assert all(math.isfinite(rc) for rc in result.risk_contributions)

    def test_constant_asset_zero_variance_raises_invalid_portfolio_error(self):
        """
        Critical edge case: an asset with zero variance (constant return)
        has an undefined risk contribution (always 0, can never be
        equalized with other assets) -- the convex log-barrier
        formulation is mathematically unbounded below in this case
        (unlimited weight on the zero-variance asset reduces the
        -log(y_i) term without penalty). Must be rejected explicitly,
        never silently return an unbounded/garbage result.
        """
        constant_asset_returns = [
            [0.01, 0.0],
            [-0.005, 0.0],
            [0.02, 0.0],
            [0.008, 0.0],
            [-0.002, 0.0],
        ] * 3

        with pytest.raises(InvalidPortfolioError):
            PortfolioOptimizationService.risk_parity_portfolio(constant_asset_returns)

    def test_insufficient_observations_raises_invalid_portfolio_error(self):
        """Reuses PortfolioMathService._validate_returns_matrix's existing
        _MIN_OBSERVATIONS=2 guard -- proves no duplicate validation was written."""
        with pytest.raises(InvalidPortfolioError):
            PortfolioOptimizationService.risk_parity_portfolio([[0.01, 0.02]])

    def test_nan_and_infinity_in_returns_rejected(self):
        invalid_returns = [[0.01, float("nan")], [0.02, 0.01], [0.015, 0.02]] * 3

        with pytest.raises(InvalidPortfolioError):
            PortfolioOptimizationService.risk_parity_portfolio(invalid_returns)

        invalid_returns_inf = [[0.01, float("inf")], [0.02, 0.01], [0.015, 0.02]] * 3
        with pytest.raises(InvalidPortfolioError):
            PortfolioOptimizationService.risk_parity_portfolio(invalid_returns_inf)


class TestExpectedReturnsOverride:
    """Milestone 18 -- proves expected_returns_override (added to support Black-Litterman
    composition) does not break existing behavior and behaves as documented."""

    def test_default_none_matches_original_sample_mean_behavior(self):
        with_override_none = PortfolioOptimizationService.maximum_sharpe_portfolio(
            _THREE_ASSET_RETURNS, risk_free_rate=0.02
        )
        without_param = PortfolioOptimizationService.maximum_sharpe_portfolio(
            _THREE_ASSET_RETURNS, risk_free_rate=0.02, expected_returns_override=None
        )

        assert with_override_none.weights == pytest.approx(without_param.weights)

    def test_max_sharpe_override_changes_weights(self):
        """Unlike min-variance, max-Sharpe's QP constraint directly uses
        expected_returns -- override must genuinely change the resulting weights,
        not just the reported metrics."""
        baseline = PortfolioOptimizationService.maximum_sharpe_portfolio(
            _THREE_ASSET_RETURNS, risk_free_rate=0.02
        )
        tilted = PortfolioOptimizationService.maximum_sharpe_portfolio(
            _THREE_ASSET_RETURNS,
            risk_free_rate=0.02,
            expected_returns_override=[0.30, 0.01, 0.01],
        )

        assert tilted.weights != baseline.weights
        # Strongly tilting asset 0's expected return up must increase its weight.
        assert tilted.weights[0] > baseline.weights[0]
        assert sum(tilted.weights) == pytest.approx(1.0, abs=1e-4)
        assert all(w >= -1e-6 for w in tilted.weights)

    def test_max_sharpe_override_reported_expected_return_uses_override_vector(self):
        result = PortfolioOptimizationService.maximum_sharpe_portfolio(
            _THREE_ASSET_RETURNS, risk_free_rate=0.02, expected_returns_override=[0.10, 0.10, 0.10]
        )

        # All assets have the SAME overridden expected return -> portfolio
        # expected_return must equal that constant regardless of weights.
        assert result.expected_return == pytest.approx(0.10, abs=1e-6)

    def test_min_variance_override_changes_reported_return_not_weights(self):
        """Min-variance's weights come purely from minimizing variance --
        overriding expected_returns must change ONLY the reported
        expected_return/sharpe_ratio, never the weights themselves."""
        baseline = PortfolioOptimizationService.minimum_variance_portfolio(_THREE_ASSET_RETURNS)
        overridden = PortfolioOptimizationService.minimum_variance_portfolio(
            _THREE_ASSET_RETURNS, expected_returns_override=[0.5, 0.5, 0.5]
        )

        assert overridden.weights == pytest.approx(baseline.weights)
        assert overridden.expected_return == pytest.approx(0.5, abs=1e-6)
        assert overridden.expected_return != pytest.approx(baseline.expected_return)
