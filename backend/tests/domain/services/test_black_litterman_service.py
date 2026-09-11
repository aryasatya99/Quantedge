"""
Unit Tests: BlackLittermanService

Establishes a mathematical regression baseline for the Black-Litterman
implementation, including a hand-calculated 2-asset numerical anchor
(TestHandCalculatedAnchor), the no-view/equilibrium-only case, view
confidence behavior, tau/risk-aversion sensitivity, and edge cases
(singular covariance, mismatched dimensions, invalid scalars).
"""

import numpy as np
import pytest

from app.domain.exceptions.domain_exceptions import InvalidPortfolioError
from app.domain.services.black_litterman_service import (
    DEFAULT_RISK_AVERSION,
    DEFAULT_TAU,
    BlackLittermanService,
    BlackLittermanView,
)

_TRADING_DAYS_PER_YEAR = 252


def _returns(seed: int, n: int, means: list[float], stds: list[float]) -> list[list[float]]:
    rng = np.random.default_rng(seed)
    return np.column_stack(
        [rng.normal(m, s, n) for m, s in zip(means, stds)]
    ).tolist()


_THREE_ASSET_RETURNS = _returns(1, 150, [0.0008, 0.0006, 0.0010], [0.010, 0.011, 0.018])


class TestNoViewCase:
    def test_posterior_equals_equilibrium_when_no_views(self):
        result = BlackLittermanService.run(
            returns_matrix=_THREE_ASSET_RETURNS,
            symbols=["A", "B", "C"],
            equilibrium_weights=[0.5, 0.3, 0.2],
            views=[],
        )

        assert result.posterior_returns == pytest.approx(result.equilibrium_returns)

    def test_equilibrium_returns_match_hand_calculated_pi_formula(self):
        weights = [0.5, 0.3, 0.2]
        risk_aversion = 2.5

        result = BlackLittermanService.run(
            returns_matrix=_THREE_ASSET_RETURNS,
            symbols=["A", "B", "C"],
            equilibrium_weights=weights,
            views=[],
            risk_aversion=risk_aversion,
        )

        returns_array = np.array(_THREE_ASSET_RETURNS)
        cov_matrix = np.cov(returns_array, rowvar=False) * _TRADING_DAYS_PER_YEAR
        expected_pi = risk_aversion * (cov_matrix @ np.array(weights))

        assert result.equilibrium_returns == pytest.approx(expected_pi.tolist())


class TestHandCalculatedAnchor:
    """
    Mathematical regression anchor -- 2 assets, fully independent
    covariance, one absolute view, hand-derived posterior via the
    textbook formula computed independently (numpy directly), NOT by
    importing BlackLittermanService internals.
    """

    def test_two_asset_one_view_matches_textbook_formula(self):
        symbols = ["A", "B"]
        # Deliberately simple, independent (diagonal) annualized covariance
        # for a clean hand-calculation.
        cov_matrix = np.array([[0.04, 0.0], [0.0, 0.09]])  # vol A=20%, vol B=30%
        equilibrium_weights = np.array([0.5, 0.5])
        risk_aversion = 2.0
        tau = 0.05

        pi = risk_aversion * (cov_matrix @ equilibrium_weights)
        # pi = 2.0 * [0.04*0.5, 0.09*0.5] = [0.04, 0.09]
        assert pi == pytest.approx([0.04, 0.09])

        # One absolute view: A's excess return = 0.10, confidence=0.5
        P = np.array([[1.0, 0.0]])
        Q = np.array([0.10])
        confidence = 0.5
        view_variance = float(P[0] @ cov_matrix @ P[0])  # = cov_matrix[0,0] = 0.04
        omega = ((1 - confidence) / confidence) * view_variance
        # omega = 1.0 * 0.04 = 0.04 (Omega NOT scaled by tau -- see
        # BlackLittermanService module docstring #2 for why).
        assert omega == pytest.approx(0.04)

        tau_sigma = tau * cov_matrix
        tau_sigma_inv = np.linalg.inv(tau_sigma)
        omega_inv = 1.0 / omega
        A_matrix = tau_sigma_inv + (P.T * omega_inv) @ P
        b_vector = tau_sigma_inv @ pi + (P.T * omega_inv) @ Q
        expected_posterior = np.linalg.solve(A_matrix, b_vector)

        # Build the exact same scenario via a returns_matrix whose sample
        # covariance (annualized) matches cov_matrix above -- constructed
        # directly from i.i.d. normal draws scaled to hit the target
        # variances closely is unstable for an exact match, so instead
        # we call the pure math functions directly with the SAME
        # cov_matrix/pi (bypassing sample estimation noise entirely,
        # this IS the anchor for the formula, not the sampling step).
        actual_posterior = BlackLittermanService.posterior_returns(
            cov_matrix=cov_matrix,
            equilibrium_returns_vector=pi,
            views=[BlackLittermanView(symbol="A", view_return=0.10, confidence=0.5)],
            symbols=symbols,
            tau=tau,
        )

        assert actual_posterior == pytest.approx(expected_posterior, rel=1e-9)
        # Sanity: posterior for A must sit strictly between equilibrium
        # (0.04) and the view (0.10) -- a partial update toward the view.
        assert 0.04 < actual_posterior[0] < 0.10
        # B (uncorrelated with A) should barely move.
        assert actual_posterior[1] == pytest.approx(pi[1], abs=1e-6)


class TestViewConfidence:
    def test_high_confidence_pulls_posterior_close_to_view(self):
        pi = np.array([0.05, 0.05])
        cov_matrix = np.array([[0.04, 0.0], [0.0, 0.04]])

        result = BlackLittermanService.posterior_returns(
            cov_matrix=cov_matrix,
            equilibrium_returns_vector=pi,
            views=[BlackLittermanView(symbol="A", view_return=0.20, confidence=0.9999)],
            symbols=["A", "B"],
            tau=0.05,
        )

        assert result[0] == pytest.approx(0.20, abs=0.01)

    def test_low_confidence_keeps_posterior_close_to_equilibrium(self):
        pi = np.array([0.05, 0.05])
        cov_matrix = np.array([[0.04, 0.0], [0.0, 0.04]])

        result = BlackLittermanService.posterior_returns(
            cov_matrix=cov_matrix,
            equilibrium_returns_vector=pi,
            views=[BlackLittermanView(symbol="A", view_return=0.20, confidence=0.01)],
            symbols=["A", "B"],
            tau=0.05,
        )

        assert result[0] == pytest.approx(0.05, abs=0.01)

    def test_confidence_monotonically_pulls_posterior_toward_view(self):
        pi = np.array([0.05, 0.05])
        cov_matrix = np.array([[0.04, 0.0], [0.0, 0.04]])
        view_return = 0.20

        posteriors_a = []
        for confidence in (0.1, 0.3, 0.5, 0.7, 0.9):
            result = BlackLittermanService.posterior_returns(
                cov_matrix=cov_matrix,
                equilibrium_returns_vector=pi,
                views=[BlackLittermanView(symbol="A", view_return=view_return, confidence=confidence)],
                symbols=["A", "B"],
                tau=0.05,
            )
            posteriors_a.append(result[0])

        # Strictly increasing toward the (higher) view return as confidence rises.
        assert all(a < b for a, b in zip(posteriors_a, posteriors_a[1:]))


class TestTauSensitivity:
    def test_larger_tau_increases_view_influence(self):
        """Larger tau widens the equilibrium uncertainty (tau*Sigma), reducing
        tau_sigma_inv's weight relative to the view term -- pulling posterior
        further toward the view for the same confidence."""
        pi = np.array([0.05, 0.05])
        cov_matrix = np.array([[0.04, 0.0], [0.0, 0.04]])
        views = [BlackLittermanView(symbol="A", view_return=0.20, confidence=0.5)]

        small_tau_result = BlackLittermanService.posterior_returns(
            cov_matrix, pi, views, ["A", "B"], tau=0.01
        )
        large_tau_result = BlackLittermanService.posterior_returns(
            cov_matrix, pi, views, ["A", "B"], tau=0.5
        )

        assert large_tau_result[0] > small_tau_result[0]


class TestRiskAversionSensitivity:
    def test_higher_risk_aversion_scales_equilibrium_returns_up(self):
        result_low = BlackLittermanService.run(
            returns_matrix=_THREE_ASSET_RETURNS,
            symbols=["A", "B", "C"],
            equilibrium_weights=[0.5, 0.3, 0.2],
            views=[],
            risk_aversion=1.0,
        )
        result_high = BlackLittermanService.run(
            returns_matrix=_THREE_ASSET_RETURNS,
            symbols=["A", "B", "C"],
            equilibrium_weights=[0.5, 0.3, 0.2],
            views=[],
            risk_aversion=5.0,
        )

        # pi = delta * Sigma * w -- linear in delta, so 5x risk_aversion -> 5x pi.
        ratio = [h / l for h, l in zip(result_high.equilibrium_returns, result_low.equilibrium_returns)]
        assert all(r == pytest.approx(5.0, rel=1e-6) for r in ratio)


class TestDefaults:
    def test_default_tau_and_risk_aversion_are_documented_values(self):
        assert DEFAULT_TAU == 0.05
        assert DEFAULT_RISK_AVERSION == 2.5

    def test_run_uses_documented_defaults_when_not_supplied(self):
        result_explicit = BlackLittermanService.run(
            returns_matrix=_THREE_ASSET_RETURNS,
            symbols=["A", "B", "C"],
            equilibrium_weights=[0.5, 0.3, 0.2],
            views=[],
            risk_aversion=DEFAULT_RISK_AVERSION,
            tau=DEFAULT_TAU,
        )
        result_default = BlackLittermanService.run(
            returns_matrix=_THREE_ASSET_RETURNS,
            symbols=["A", "B", "C"],
            equilibrium_weights=[0.5, 0.3, 0.2],
            views=[],
        )

        assert result_explicit.equilibrium_returns == result_default.equilibrium_returns


class TestValidation:
    def test_symbols_and_weights_length_mismatch_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "B", "C"],
                equilibrium_weights=[0.5, 0.5],
                views=[],
            )

    def test_returns_matrix_columns_must_match_symbols(self):
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "B"],
                equilibrium_weights=[0.5, 0.5],
                views=[],
            )

    def test_equilibrium_weights_not_summing_to_one_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "B", "C"],
                equilibrium_weights=[0.5, 0.5, 0.5],
                views=[],
            )

    def test_negative_equilibrium_weight_rejected_long_only(self):
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "B", "C"],
                equilibrium_weights=[1.2, -0.1, -0.1],
                views=[],
            )

    def test_duplicate_symbols_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "A", "C"],
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[],
            )

    def test_view_on_unknown_symbol_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "B", "C"],
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[BlackLittermanView(symbol="ZZZ", view_return=0.1, confidence=0.5)],
            )

    def test_view_confidence_out_of_range_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "B", "C"],
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[BlackLittermanView(symbol="A", view_return=0.1, confidence=0.0)],
            )
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "B", "C"],
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[BlackLittermanView(symbol="A", view_return=0.1, confidence=1.5)],
            )

    def test_view_return_non_finite_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "B", "C"],
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[BlackLittermanView(symbol="A", view_return=float("nan"), confidence=0.5)],
            )
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "B", "C"],
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[BlackLittermanView(symbol="A", view_return=float("inf"), confidence=0.5)],
            )

    @pytest.mark.parametrize("risk_aversion", [0.0, -1.0, float("nan"), float("inf")])
    def test_invalid_risk_aversion_rejected(self, risk_aversion):
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "B", "C"],
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[],
                risk_aversion=risk_aversion,
            )

    @pytest.mark.parametrize("tau", [0.0, -0.01, float("nan"), float("inf")])
    def test_invalid_tau_rejected(self, tau):
        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=_THREE_ASSET_RETURNS,
                symbols=["A", "B", "C"],
                equilibrium_weights=[0.5, 0.3, 0.2],
                views=[],
                tau=tau,
            )

    def test_constant_asset_view_rejected(self):
        """A view on an asset with zero variance would need Omega=0 with
        confidence < 1 -- mathematically undefined, must be rejected."""
        constant_asset_returns = [[0.001, 0.0], [0.0015, 0.0], [0.0009, 0.0]] * 5

        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=constant_asset_returns,
                symbols=["A", "B"],
                equilibrium_weights=[0.5, 0.5],
                views=[BlackLittermanView(symbol="B", view_return=0.05, confidence=0.5)],
            )

    def test_identical_assets_singular_covariance_raises_clean_error(self):
        """Perfectly correlated identical assets -> singular tau*Sigma -> must
        raise InvalidPortfolioError, never crash with a raw LinAlgError."""
        base = [0.01, -0.005, 0.02, 0.008, -0.002, 0.015, -0.01, 0.005] * 5
        identical_returns = [[v, v] for v in base]

        with pytest.raises(InvalidPortfolioError):
            BlackLittermanService.run(
                returns_matrix=identical_returns,
                symbols=["A", "B"],
                equilibrium_weights=[0.5, 0.5],
                views=[BlackLittermanView(symbol="A", view_return=0.1, confidence=0.5)],
            )


class TestSingleAndMultiAsset:
    def test_single_asset_no_view(self):
        single_asset_returns = [[0.01], [-0.005], [0.02], [0.008], [-0.002]] * 3

        result = BlackLittermanService.run(
            returns_matrix=single_asset_returns,
            symbols=["A"],
            equilibrium_weights=[1.0],
            views=[],
        )

        assert len(result.equilibrium_returns) == 1
        assert len(result.posterior_returns) == 1
        assert result.posterior_returns == pytest.approx(result.equilibrium_returns)

    def test_single_asset_with_view(self):
        single_asset_returns = [[0.01], [-0.005], [0.02], [0.008], [-0.002]] * 3

        result = BlackLittermanService.run(
            returns_matrix=single_asset_returns,
            symbols=["A"],
            equilibrium_weights=[1.0],
            views=[BlackLittermanView(symbol="A", view_return=0.15, confidence=0.9)],
        )

        assert len(result.posterior_returns) == 1
        assert np.isfinite(result.posterior_returns[0])

    def test_multiple_views_all_finite(self):
        result = BlackLittermanService.run(
            returns_matrix=_THREE_ASSET_RETURNS,
            symbols=["A", "B", "C"],
            equilibrium_weights=[0.5, 0.3, 0.2],
            views=[
                BlackLittermanView(symbol="A", view_return=0.15, confidence=0.8),
                BlackLittermanView(symbol="C", view_return=-0.05, confidence=0.6),
            ],
        )

        assert all(np.isfinite(v) for v in result.posterior_returns)
        assert len(result.posterior_returns) == 3

    def test_highly_correlated_assets_do_not_crash(self):
        rng = np.random.default_rng(21)
        base_signal = rng.normal(0.0006, 0.015, 100)
        noise = rng.normal(0, 0.0005, 100)
        correlated_returns = [
            [float(base_signal[i]), float(base_signal[i] * 1.01 + noise[i])] for i in range(100)
        ]

        result = BlackLittermanService.run(
            returns_matrix=correlated_returns,
            symbols=["A", "B"],
            equilibrium_weights=[0.5, 0.5],
            views=[BlackLittermanView(symbol="A", view_return=0.1, confidence=0.7)],
        )

        assert all(np.isfinite(v) for v in result.posterior_returns)
