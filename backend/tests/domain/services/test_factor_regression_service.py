"""
Unit Tests: FactorRegressionService

Generic Multi-Factor Model (R = alpha + F*beta + epsilon) via OLS --
TERPISAH dari FactorModelService (univariate per-factor exposure
terhadap whitelist, lihat test_factor_model_service.py) dan
FamaFrenchService (regresi hardcoded 3-factor, lihat
test_fama_french_service.py). Expected values dihitung tangan/lewat
np.linalg.lstsq langsung di komentar/kode test, TIDAK PERNAH
mengimpor internal FactorRegressionService untuk membuat expected value.
"""

import warnings

import numpy as np
import pytest

from app.domain.exceptions.domain_exceptions import InvalidFactorModelError
from app.domain.services.capm_service import CAPMService
from app.domain.services.factor_regression_service import FactorRegressionService


class TestSingleFactorRegression:
    def test_hand_calculated_alpha_and_beta(self):
        # y = 0.6 + 1.96*x (approx) -- verified independently via
        # np.linalg.lstsq on the same fixture outside the service.
        x = [1.0, 2.0, 3.0, 4.0, 5.0]
        y = [2.6, 4.5, 6.4, 8.5, 10.4]

        result = FactorRegressionService.regress(
            asset_returns=y, factor_returns={"FACTOR_A": x}
        )

        assert result.alpha == pytest.approx(0.6, abs=1e-9)
        assert result.factor_loadings["FACTOR_A"] == pytest.approx(1.96, abs=1e-9)
        assert result.r_squared == pytest.approx(0.9996877276985532, abs=1e-9)

    def test_residuals_and_predicted_returns_reconcile(self):
        x = [1.0, 2.0, 3.0, 4.0, 5.0]
        y = [2.6, 4.5, 6.4, 8.5, 10.4]

        result = FactorRegressionService.regress(
            asset_returns=y, factor_returns={"FACTOR_A": x}
        )

        for i in range(len(y)):
            assert result.predicted_returns[i] + result.residuals[i] == pytest.approx(y[i])

    def test_factor_loadings_preserves_key_name(self):
        x = [0.01, 0.02, -0.01, 0.03, 0.0, 0.015]
        y = [0.02, 0.03, -0.005, 0.04, 0.01, 0.025]

        result = FactorRegressionService.regress(
            asset_returns=y, factor_returns={"MOMENTUM": x}
        )

        assert set(result.factor_loadings.keys()) == {"MOMENTUM"}


class TestMultiFactorRegression:
    def test_two_factors_matches_numpy_lstsq_directly(self):
        rng = np.random.default_rng(42)
        n = 30
        f1 = rng.normal(0, 0.02, n)
        f2 = rng.normal(0, 0.015, n)
        noise = rng.normal(0, 0.001, n)
        y = 0.001 + 1.2 * f1 - 0.4 * f2 + noise

        result = FactorRegressionService.regress(
            asset_returns=y.tolist(), factor_returns={"F1": f1.tolist(), "F2": f2.tolist()}
        )

        design = np.column_stack([np.ones(n), f1, f2])
        expected_coef, *_ = np.linalg.lstsq(design, y, rcond=None)

        assert result.alpha == pytest.approx(expected_coef[0])
        assert result.factor_loadings["F1"] == pytest.approx(expected_coef[1])
        assert result.factor_loadings["F2"] == pytest.approx(expected_coef[2])

    def test_r_squared_and_adjusted_r_squared_hand_calculated(self):
        rng = np.random.default_rng(7)
        n = 20
        f1 = rng.normal(0, 0.02, n)
        f2 = rng.normal(0, 0.01, n)
        y = 0.0005 + 0.8 * f1 + 0.3 * f2 + rng.normal(0, 0.0005, n)

        result = FactorRegressionService.regress(
            asset_returns=y.tolist(), factor_returns={"F1": f1.tolist(), "F2": f2.tolist()}
        )

        design = np.column_stack([np.ones(n), f1, f2])
        coef, *_ = np.linalg.lstsq(design, y, rcond=None)
        predicted = design @ coef
        ss_res = np.sum((y - predicted) ** 2)
        ss_tot = np.sum((y - np.mean(y)) ** 2)
        expected_r2 = 1 - ss_res / ss_tot
        k = 2
        expected_adj_r2 = 1 - (1 - expected_r2) * (n - 1) / (n - k - 1)

        assert result.r_squared == pytest.approx(expected_r2)
        assert result.adjusted_r_squared == pytest.approx(expected_adj_r2)


class TestConstantTargetReturn:
    def test_constant_asset_returns_gives_zero_r_squared_not_nan(self):
        x = [0.01, 0.02, -0.01, 0.03, 0.0]
        y = [0.05, 0.05, 0.05, 0.05, 0.05]

        result = FactorRegressionService.regress(asset_returns=y, factor_returns={"F": x})

        assert result.r_squared == 0.0
        assert not np.isnan(result.r_squared)
        assert not np.isnan(result.adjusted_r_squared)


class TestValidation:
    def test_empty_asset_returns_rejected(self):
        with pytest.raises(InvalidFactorModelError):
            FactorRegressionService.regress(asset_returns=[], factor_returns={"F": []})

    def test_empty_factor_returns_rejected(self):
        with pytest.raises(InvalidFactorModelError):
            FactorRegressionService.regress(asset_returns=[0.01, 0.02, 0.03], factor_returns={})

    def test_mismatched_observation_counts_rejected(self):
        with pytest.raises(InvalidFactorModelError):
            FactorRegressionService.regress(
                asset_returns=[0.01, 0.02, 0.03], factor_returns={"F": [0.01, 0.02]}
            )

    def test_nan_in_asset_returns_rejected(self):
        with pytest.raises(InvalidFactorModelError):
            FactorRegressionService.regress(
                asset_returns=[0.01, float("nan"), 0.03, 0.02],
                factor_returns={"F": [0.01, 0.02, 0.03, 0.015]},
            )

    def test_infinity_in_factor_returns_rejected(self):
        with pytest.raises(InvalidFactorModelError):
            FactorRegressionService.regress(
                asset_returns=[0.01, 0.02, 0.03, 0.02],
                factor_returns={"F": [0.01, float("inf"), 0.03, 0.015]},
            )

    def test_insufficient_observations_for_degrees_of_freedom_rejected(self):
        # 1 factor needs >= 1 + 2 = 3 observations minimum.
        with pytest.raises(InvalidFactorModelError):
            FactorRegressionService.regress(
                asset_returns=[0.01, 0.02], factor_returns={"F": [0.01, 0.02]}
            )

    def test_exactly_minimum_observations_accepted(self):
        result = FactorRegressionService.regress(
            asset_returns=[0.01, 0.02, 0.015], factor_returns={"F": [0.01, 0.02, 0.005]}
        )

        assert result.alpha is not None

    def test_constant_factor_is_rank_deficient_and_rejected(self):
        with pytest.raises(InvalidFactorModelError):
            FactorRegressionService.regress(
                asset_returns=[0.01, 0.02, 0.03, 0.04],
                factor_returns={"F": [0.05, 0.05, 0.05, 0.05]},
            )

    def test_perfectly_collinear_factors_rejected(self):
        f1 = [0.01, 0.02, -0.01, 0.03, 0.0]
        f2 = [0.02, 0.04, -0.02, 0.06, 0.0]  # f2 = 2*f1, perfectly collinear
        with pytest.raises(InvalidFactorModelError):
            FactorRegressionService.regress(
                asset_returns=[0.01, 0.02, 0.0, 0.03, 0.01], factor_returns={"F1": f1, "F2": f2}
            )

    def test_insufficient_observations_for_two_factors_rejected(self):
        # 2 factors need >= 2 + 2 = 4 observations minimum.
        with pytest.raises(InvalidFactorModelError):
            FactorRegressionService.regress(
                asset_returns=[0.01, 0.02, 0.03],
                factor_returns={"F1": [0.01, 0.02, 0.03], "F2": [0.02, 0.01, 0.03]},
            )


class TestCapmReconciliation:
    """
    MANDATORY cross-check: for a ONE-factor model, FactorRegressionService's
    beta must reconcile with CAPMService.calculate_beta -- both are, for
    this special case, mathematically the same simple-linear-regression
    slope (Cov(asset,factor)/Var(factor)). This guards against two
    incompatible beta implementations silently diverging.
    """

    def test_one_factor_beta_matches_capm_beta(self):
        rng = np.random.default_rng(99)
        n = 50
        market_returns = rng.normal(0.0005, 0.015, n)
        asset_returns = 0.0002 + 1.35 * market_returns + rng.normal(0, 0.002, n)

        factor_result = FactorRegressionService.regress(
            asset_returns=asset_returns.tolist(),
            factor_returns={"MARKET": market_returns.tolist()},
        )
        capm_beta = CAPMService.calculate_beta(asset_returns.tolist(), market_returns.tolist())

        assert factor_result.factor_loadings["MARKET"] == pytest.approx(capm_beta, rel=1e-9)

    def test_capm_alpha_and_factor_regression_alpha_are_related_but_not_identical_in_general(self):
        """
        CAPMResult.alpha = actual_asset_mean_return - CAPM_expected_return
        (which itself depends on risk_free_rate), while
        FactorRegressionResult.alpha is the OLS intercept (independent of
        any risk_free_rate). They are DIFFERENT quantities in general --
        this test documents/proves the difference rather than hiding it.
        """
        rng = np.random.default_rng(11)
        n = 40
        market_returns = rng.normal(0.0004, 0.012, n)
        asset_returns = 0.0003 + 0.9 * market_returns + rng.normal(0, 0.0015, n)
        risk_free_rate = 0.0001

        factor_result = FactorRegressionService.regress(
            asset_returns=asset_returns.tolist(),
            factor_returns={"MARKET": market_returns.tolist()},
        )
        capm_result = CAPMService.analyze(
            asset_returns=asset_returns.tolist(),
            market_returns=market_returns.tolist(),
            risk_free_rate=risk_free_rate,
        )

        # betas still reconcile (same math)...
        assert factor_result.factor_loadings["MARKET"] == pytest.approx(capm_result.beta, rel=1e-9)
        # ...but alpha definitions differ (OLS intercept vs CAPM alpha
        # relative to a nonzero risk_free_rate) -- NOT expected to match.
        assert factor_result.alpha != pytest.approx(capm_result.alpha, abs=1e-9)


class TestOutputValidity:
    """
    Guards that a regression which cannot be estimated validly NEVER
    returns NaN/Infinity silently, and that a valid, well-conditioned
    regression is computed without spurious numerical warnings.
    """

    @staticmethod
    def _five_factor_fixture(seed: int, n: int = 200):
        rng = np.random.default_rng(seed)
        mkt = rng.normal(0, 0.015, n)
        smb = rng.normal(0, 0.008, n)
        hml = rng.normal(0, 0.007, n)
        rmw = rng.normal(0, 0.006, n)
        cma = rng.normal(0, 0.005, n)
        y = 0.0005 + 1.3 * mkt + rng.normal(0, 0.0005, n)
        return y, {"MKT": mkt, "SMB": smb, "HML": hml, "RMW": rmw, "CMA": cma}

    def test_well_conditioned_regression_emits_no_runtime_warning(self):
        # CASE A -- a valid multi-factor regression must complete cleanly.
        # `@`/np.matmul trips a spurious "invalid value / divide by zero
        # encountered in matmul" RuntimeWarning on NumPy 2.x + Apple
        # Accelerate even though the result is finite; the service uses
        # np.einsum precisely to avoid that. Promote RuntimeWarning to an
        # error so a regression here fails the test.
        y, factors = self._five_factor_fixture(seed=41)
        series = {name: col.tolist() for name, col in factors.items()}

        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            result = FactorRegressionService.regress(
                asset_returns=y.tolist(), factor_returns=series
            )

        assert np.isfinite(result.alpha)
        assert all(np.isfinite(v) for v in result.factor_loadings.values())
        assert np.isfinite(result.r_squared)
        assert np.isfinite(result.adjusted_r_squared)
        assert all(np.isfinite(p) for p in result.predicted_returns)
        assert all(np.isfinite(r) for r in result.residuals)

    def test_well_conditioned_regression_matches_numpy_lstsq(self):
        # CASE A -- the einsum reconstruction must not change the estimates.
        y, factors = self._five_factor_fixture(seed=7)
        series = {name: col.tolist() for name, col in factors.items()}

        result = FactorRegressionService.regress(
            asset_returns=y.tolist(), factor_returns=series
        )

        design = np.column_stack([np.ones(len(y)), *factors.values()])
        expected, *_ = np.linalg.lstsq(design, y, rcond=None)
        assert result.alpha == pytest.approx(float(expected[0]), rel=1e-9, abs=1e-12)
        for i, name in enumerate(series, start=1):
            assert result.factor_loadings[name] == pytest.approx(
                float(expected[i]), rel=1e-9, abs=1e-12
            )

    def test_severely_ill_conditioned_input_never_returns_nan_or_inf(self):
        # CASE B -- factors that are near-collinear (not EXACTLY collinear,
        # so they can pass the exact matrix_rank check) must resolve to
        # EITHER a fully finite result OR an explicit InvalidFactorModelError
        # -- never a silently-NaN/Inf result treated as valid.
        rng = np.random.default_rng(123)
        n = 60
        base = rng.normal(0, 0.01, n)
        f1 = base
        f2 = base + rng.normal(0, 1e-13, n)  # ~identical to f1
        f3 = base + rng.normal(0, 1e-13, n)  # ~identical to f1
        y = (0.001 + 2.0 * base + rng.normal(0, 0.001, n)).tolist()
        series = {"F1": f1.tolist(), "F2": f2.tolist(), "F3": f3.tolist()}

        try:
            result = FactorRegressionService.regress(
                asset_returns=y, factor_returns=series
            )
        except InvalidFactorModelError:
            return  # explicit rejection is an acceptable outcome

        assert np.isfinite(result.alpha)
        assert all(np.isfinite(v) for v in result.factor_loadings.values())
        assert np.isfinite(result.r_squared)
        assert np.isfinite(result.adjusted_r_squared)
        assert all(np.isfinite(p) for p in result.predicted_returns)
