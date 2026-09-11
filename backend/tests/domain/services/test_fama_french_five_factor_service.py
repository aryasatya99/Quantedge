"""
Unit Tests: FamaFrenchFiveFactorService

Fama-French 5-Factor Model (MKT-RF, SMB, HML, RMW, CMA) -- delegates
ENTIRELY to FactorRegressionService (Generic Multi-Factor Model,
already tested independently in test_factor_regression_service.py).
These tests focus on: (1) known-coefficient recovery for the 5-factor
case specifically, (2) correct factor_loadings -> named-field mapping
(beta_market/beta_smb/beta_hml/beta_rmw/beta_cma), (3) that validation
failures from the underlying FactorRegressionService propagate
correctly, (4) reconciliation with the existing FF3 (FamaFrenchService)
and CAPM implementations.
"""

import numpy as np
import pytest

from app.domain.exceptions.domain_exceptions import InvalidFactorModelError
from app.domain.services.capm_service import CAPMService
from app.domain.services.fama_french_five_factor_service import FamaFrenchFiveFactorService
from app.domain.services.fama_french_service import FamaFrenchService
from app.domain.services.factor_regression_service import FactorRegressionService


def _synthetic_five_factor_data(seed: int, n: int = 40):
    rng = np.random.default_rng(seed)
    mkt = rng.normal(0, 0.015, n)
    smb = rng.normal(0, 0.008, n)
    hml = rng.normal(0, 0.007, n)
    rmw = rng.normal(0, 0.006, n)
    cma = rng.normal(0, 0.005, n)
    noise = rng.normal(0, 0.0005, n)
    y = 0.001 + 1.20 * mkt - 0.40 * smb + 0.70 * hml + 0.30 * rmw - 0.20 * cma + noise
    return y, mkt, smb, hml, rmw, cma


class TestEstimateKnownCoefficients:
    def test_recovers_known_coefficients_within_tolerance(self):
        y, mkt, smb, hml, rmw, cma = _synthetic_five_factor_data(seed=5)

        result = FamaFrenchFiveFactorService.estimate(
            asset_excess_returns=y.tolist(),
            market_excess_returns=mkt.tolist(),
            smb_returns=smb.tolist(),
            hml_returns=hml.tolist(),
            rmw_returns=rmw.tolist(),
            cma_returns=cma.tolist(),
        )

        assert result.alpha == pytest.approx(0.001, abs=0.001)
        assert result.beta_market == pytest.approx(1.20, abs=0.05)
        assert result.beta_smb == pytest.approx(-0.40, abs=0.08)
        assert result.beta_hml == pytest.approx(0.70, abs=0.08)
        assert result.beta_rmw == pytest.approx(0.30, abs=0.08)
        assert result.beta_cma == pytest.approx(-0.20, abs=0.08)
        assert result.r_squared > 0.9

    def test_residuals_and_predicted_returns_reconcile(self):
        y, mkt, smb, hml, rmw, cma = _synthetic_five_factor_data(seed=5)

        result = FamaFrenchFiveFactorService.estimate(
            asset_excess_returns=y.tolist(),
            market_excess_returns=mkt.tolist(),
            smb_returns=smb.tolist(),
            hml_returns=hml.tolist(),
            rmw_returns=rmw.tolist(),
            cma_returns=cma.tolist(),
        )

        for i in range(len(y)):
            assert result.predicted_returns[i] + result.residuals[i] == pytest.approx(
                float(y[i])
            )

    def test_adjusted_r_squared_less_than_or_equal_r_squared(self):
        y, mkt, smb, hml, rmw, cma = _synthetic_five_factor_data(seed=5)

        result = FamaFrenchFiveFactorService.estimate(
            asset_excess_returns=y.tolist(),
            market_excess_returns=mkt.tolist(),
            smb_returns=smb.tolist(),
            hml_returns=hml.tolist(),
            rmw_returns=rmw.tolist(),
            cma_returns=cma.tolist(),
        )

        assert result.adjusted_r_squared <= result.r_squared


class TestValidationDelegatesToFactorRegressionService:
    def _valid_series(self, n=15):
        rng = np.random.default_rng(1)
        return {name: rng.normal(0, 0.01, n).tolist() for name in ("y", "mkt", "smb", "hml", "rmw", "cma")}

    def test_mismatched_lengths_rejected(self):
        series = self._valid_series()
        with pytest.raises(InvalidFactorModelError):
            FamaFrenchFiveFactorService.estimate(
                asset_excess_returns=series["y"],
                market_excess_returns=series["mkt"][:-1],
                smb_returns=series["smb"],
                hml_returns=series["hml"],
                rmw_returns=series["rmw"],
                cma_returns=series["cma"],
            )

    def test_nan_rejected(self):
        series = self._valid_series()
        series["rmw"][0] = float("nan")
        with pytest.raises(InvalidFactorModelError):
            FamaFrenchFiveFactorService.estimate(
                asset_excess_returns=series["y"],
                market_excess_returns=series["mkt"],
                smb_returns=series["smb"],
                hml_returns=series["hml"],
                rmw_returns=series["rmw"],
                cma_returns=series["cma"],
            )

    def test_infinity_rejected(self):
        series = self._valid_series()
        series["cma"][0] = float("inf")
        with pytest.raises(InvalidFactorModelError):
            FamaFrenchFiveFactorService.estimate(
                asset_excess_returns=series["y"],
                market_excess_returns=series["mkt"],
                smb_returns=series["smb"],
                hml_returns=series["hml"],
                rmw_returns=series["rmw"],
                cma_returns=series["cma"],
            )

    def test_insufficient_observations_rejected(self):
        # 5 factors need >= 5 + 2 = 7 observations minimum (FactorRegressionService rule).
        rng = np.random.default_rng(2)
        short = {name: rng.normal(0, 0.01, 6).tolist() for name in ("y", "mkt", "smb", "hml", "rmw", "cma")}
        with pytest.raises(InvalidFactorModelError):
            FamaFrenchFiveFactorService.estimate(
                asset_excess_returns=short["y"],
                market_excess_returns=short["mkt"],
                smb_returns=short["smb"],
                hml_returns=short["hml"],
                rmw_returns=short["rmw"],
                cma_returns=short["cma"],
            )

    def test_constant_factor_is_rank_deficient_and_rejected(self):
        series = self._valid_series()
        series["cma"] = [0.01] * len(series["y"])
        with pytest.raises(InvalidFactorModelError):
            FamaFrenchFiveFactorService.estimate(
                asset_excess_returns=series["y"],
                market_excess_returns=series["mkt"],
                smb_returns=series["smb"],
                hml_returns=series["hml"],
                rmw_returns=series["rmw"],
                cma_returns=series["cma"],
            )

    def test_perfectly_collinear_factors_rejected(self):
        series = self._valid_series()
        series["cma"] = [2 * v for v in series["mkt"]]  # CMA = 2*MKT, perfectly collinear
        with pytest.raises(InvalidFactorModelError):
            FamaFrenchFiveFactorService.estimate(
                asset_excess_returns=series["y"],
                market_excess_returns=series["mkt"],
                smb_returns=series["smb"],
                hml_returns=series["hml"],
                rmw_returns=series["rmw"],
                cma_returns=series["cma"],
            )


class TestFactorRegressionServiceReconciliation:
    """
    MANDATORY: FamaFrenchFiveFactorService must be a thin wrapper --
    delegating the SAME asset/factor series to FactorRegressionService
    directly must reproduce byte-identical alpha/betas/R².
    """

    def test_thin_wrapper_reproduces_generic_regression_exactly(self):
        y, mkt, smb, hml, rmw, cma = _synthetic_five_factor_data(seed=17)

        ff5_result = FamaFrenchFiveFactorService.estimate(
            asset_excess_returns=y.tolist(),
            market_excess_returns=mkt.tolist(),
            smb_returns=smb.tolist(),
            hml_returns=hml.tolist(),
            rmw_returns=rmw.tolist(),
            cma_returns=cma.tolist(),
        )

        generic_result = FactorRegressionService.regress(
            asset_returns=y.tolist(),
            factor_returns={
                "MKT-RF": mkt.tolist(),
                "SMB": smb.tolist(),
                "HML": hml.tolist(),
                "RMW": rmw.tolist(),
                "CMA": cma.tolist(),
            },
        )

        assert ff5_result.alpha == generic_result.alpha
        assert ff5_result.beta_market == generic_result.factor_loadings["MKT-RF"]
        assert ff5_result.beta_smb == generic_result.factor_loadings["SMB"]
        assert ff5_result.beta_hml == generic_result.factor_loadings["HML"]
        assert ff5_result.beta_rmw == generic_result.factor_loadings["RMW"]
        assert ff5_result.beta_cma == generic_result.factor_loadings["CMA"]
        assert ff5_result.r_squared == generic_result.r_squared
        assert ff5_result.adjusted_r_squared == generic_result.adjusted_r_squared


class TestFF3Reconciliation:
    """
    Given identical asset/MKT-RF/SMB/HML series, the EXISTING FF3
    implementation (FamaFrenchService, untouched by this task) must
    produce results consistent with FactorRegressionService for the
    same 3 factors -- proving no incompatible second regression
    implementation has silently developed.
    """

    def test_ff3_matches_generic_three_factor_regression(self):
        y, mkt, smb, hml, _rmw, _cma = _synthetic_five_factor_data(seed=23)
        # Rebuild y using only 3 factors so FF3's own model is well-specified.
        y3 = 0.0008 + 1.1 * mkt - 0.3 * smb + 0.5 * hml

        ff3_result = FamaFrenchService.estimate(
            asset_excess_returns=y3.tolist(),
            market_excess_returns=mkt.tolist(),
            smb_returns=smb.tolist(),
            hml_returns=hml.tolist(),
        )

        generic_result = FactorRegressionService.regress(
            asset_returns=y3.tolist(),
            factor_returns={"MKT-RF": mkt.tolist(), "SMB": smb.tolist(), "HML": hml.tolist()},
        )

        assert ff3_result.alpha == pytest.approx(generic_result.alpha)
        assert ff3_result.beta_market == pytest.approx(generic_result.factor_loadings["MKT-RF"])
        assert ff3_result.beta_smb == pytest.approx(generic_result.factor_loadings["SMB"])
        assert ff3_result.beta_hml == pytest.approx(generic_result.factor_loadings["HML"])
        assert ff3_result.r_squared == pytest.approx(generic_result.r_squared)


class TestCapmRelationship:
    """
    FF5's market beta is a CONDITIONAL exposure (controlling for SMB/
    HML/RMW/CMA) and must NOT be expected to equal the unconditional
    CAPM beta in general -- this test demonstrates/documents the
    divergence rather than incorrectly asserting equality.
    """

    def test_ff5_market_beta_diverges_from_capm_beta_when_other_factors_matter(self):
        y, mkt, smb, hml, rmw, cma = _synthetic_five_factor_data(seed=31)

        ff5_result = FamaFrenchFiveFactorService.estimate(
            asset_excess_returns=y.tolist(),
            market_excess_returns=mkt.tolist(),
            smb_returns=smb.tolist(),
            hml_returns=hml.tolist(),
            rmw_returns=rmw.tolist(),
            cma_returns=cma.tolist(),
        )
        capm_beta = CAPMService.calculate_beta(y.tolist(), mkt.tolist())

        assert ff5_result.beta_market != pytest.approx(capm_beta, rel=1e-6)

    def test_ff5_market_beta_matches_capm_when_other_factors_have_zero_true_loading(self):
        """
        Degenerate sanity check: if SMB/HML/RMW/CMA are pure noise
        UNCORRELATED with MKT and contribute nothing to y (pure
        single-factor market model), FF5's conditional market beta
        should closely approximate the unconditional CAPM beta.
        """
        rng = np.random.default_rng(41)
        n = 200
        mkt = rng.normal(0, 0.015, n)
        # independent noise factors, NOT used to construct y at all.
        smb = rng.normal(0, 0.008, n)
        hml = rng.normal(0, 0.007, n)
        rmw = rng.normal(0, 0.006, n)
        cma = rng.normal(0, 0.005, n)
        y = 0.0005 + 1.3 * mkt + rng.normal(0, 0.0005, n)

        ff5_result = FamaFrenchFiveFactorService.estimate(
            asset_excess_returns=y.tolist(),
            market_excess_returns=mkt.tolist(),
            smb_returns=smb.tolist(),
            hml_returns=hml.tolist(),
            rmw_returns=rmw.tolist(),
            cma_returns=cma.tolist(),
        )
        capm_beta = CAPMService.calculate_beta(y.tolist(), mkt.tolist())

        assert ff5_result.beta_market == pytest.approx(capm_beta, abs=0.05)
