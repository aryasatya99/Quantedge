"""
Unit Tests: FamaFrenchService

No domain-level tests existed for this service before this task
(discovered during the Factor Model audit -- only use-case/router-level
tests existed). These establish a regression baseline for its existing,
unmodified OLS implementation (np.linalg.lstsq over a hardcoded
[intercept, market, SMB, HML] design matrix). Expected values computed
independently via np.linalg.lstsq directly in comments/test code, never
by importing FamaFrenchService's own internals.
"""

import numpy as np
import pytest

from app.domain.services.fama_french_service import FamaFrenchService

_ASSET = [0.012, -0.005, 0.020, 0.008, -0.010, 0.015, 0.003, -0.002]
_MARKET = [0.010, -0.004, 0.018, 0.006, -0.008, 0.012, 0.002, -0.001]
_SMB = [0.002, 0.001, -0.001, 0.003, 0.000, 0.002, -0.001, 0.001]
_HML = [-0.001, 0.002, 0.001, -0.002, 0.001, 0.000, 0.002, -0.001]


class TestEstimate:
    def test_hand_calculated_coefficients_match_numpy_lstsq(self):
        result = FamaFrenchService.estimate(
            asset_excess_returns=_ASSET,
            market_excess_returns=_MARKET,
            smb_returns=_SMB,
            hml_returns=_HML,
        )

        design = np.column_stack([np.ones(8), _MARKET, _SMB, _HML])
        expected_coef, *_ = np.linalg.lstsq(design, np.array(_ASSET), rcond=None)

        assert result.alpha == pytest.approx(expected_coef[0])
        assert result.beta_market == pytest.approx(expected_coef[1])
        assert result.beta_smb == pytest.approx(expected_coef[2])
        assert result.beta_hml == pytest.approx(expected_coef[3])

    def test_r_squared_hand_calculated(self):
        result = FamaFrenchService.estimate(
            asset_excess_returns=_ASSET,
            market_excess_returns=_MARKET,
            smb_returns=_SMB,
            hml_returns=_HML,
        )

        design = np.column_stack([np.ones(8), _MARKET, _SMB, _HML])
        coef, *_ = np.linalg.lstsq(design, np.array(_ASSET), rcond=None)
        predicted = design @ coef
        ss_res = np.sum((np.array(_ASSET) - predicted) ** 2)
        ss_tot = np.sum((np.array(_ASSET) - np.mean(_ASSET)) ** 2)
        expected_r2 = 1 - ss_res / ss_tot

        assert result.r_squared == pytest.approx(expected_r2)

    def test_zero_beta_when_asset_is_pure_market(self):
        """An asset that IS the market (SMB/HML both zero-effect) should have beta_market ~ 1."""
        market = [0.01, -0.02, 0.015, 0.005, -0.01, 0.02, 0.0, -0.005]
        zero_factor = [0.0] * 8

        result = FamaFrenchService.estimate(
            asset_excess_returns=market,
            market_excess_returns=market,
            smb_returns=[0.001, -0.001, 0.002, 0.0, -0.002, 0.001, 0.0, 0.001],
            # NOT a scalar multiple of smb_returns (would be perfectly
            # collinear -> design matrix rank-deficient).
            hml_returns=[0.0002, 0.0004, -0.0003, 0.0001, 0.0005, -0.0002, 0.0003, -0.0001],
        )

        assert result.beta_market == pytest.approx(1.0, abs=1e-6)

    def test_constant_asset_returns_gives_zero_r_squared(self):
        constant_asset = [0.01] * 8

        result = FamaFrenchService.estimate(
            asset_excess_returns=constant_asset,
            market_excess_returns=_MARKET,
            smb_returns=_SMB,
            hml_returns=_HML,
        )

        assert result.r_squared == 0.0


class TestDiagnosticParityWithFactorRegressionService:
    """
    FamaFrenchService (FF3) sekarang mendelegasikan SELURUH matematika
    ke FactorRegressionService (SAMA PERSIS pola FamaFrenchFiveFactorService)
    -- tests ini membuktikan (1) FF3 sekarang punya diagnostik yang SAMA
    lengkapnya dengan FF5 (residuals/predicted_returns/adjusted_r_squared,
    sebelumnya HANYA field alpha/beta/r_squared), dan (2) hasil regresi
    IDENTIK dengan memanggil FactorRegressionService langsung dengan
    factor_returns dict yang setara -- membuktikan TIDAK ADA rumus kedua.
    """

    def test_ff3_exposes_residuals_predicted_returns_and_adjusted_r_squared(self):
        result = FamaFrenchService.estimate(
            asset_excess_returns=_ASSET,
            market_excess_returns=_MARKET,
            smb_returns=_SMB,
            hml_returns=_HML,
        )

        assert len(result.residuals) == len(_ASSET)
        assert len(result.predicted_returns) == len(_ASSET)
        assert isinstance(result.adjusted_r_squared, float)
        assert result.adjusted_r_squared <= result.r_squared or result.adjusted_r_squared == pytest.approx(
            result.r_squared
        )

    def test_ff3_result_identical_to_direct_factor_regression_service_call(self):
        from app.domain.services.factor_regression_service import FactorRegressionService

        ff3_result = FamaFrenchService.estimate(
            asset_excess_returns=_ASSET,
            market_excess_returns=_MARKET,
            smb_returns=_SMB,
            hml_returns=_HML,
        )
        direct = FactorRegressionService.regress(
            asset_returns=_ASSET,
            factor_returns={"MKT-RF": _MARKET, "SMB": _SMB, "HML": _HML},
        )

        assert ff3_result.alpha == pytest.approx(direct.alpha)
        assert ff3_result.beta_market == pytest.approx(direct.factor_loadings["MKT-RF"])
        assert ff3_result.beta_smb == pytest.approx(direct.factor_loadings["SMB"])
        assert ff3_result.beta_hml == pytest.approx(direct.factor_loadings["HML"])
        assert ff3_result.r_squared == pytest.approx(direct.r_squared)
        assert ff3_result.adjusted_r_squared == pytest.approx(direct.adjusted_r_squared)
        assert ff3_result.residuals == pytest.approx(direct.residuals)

    def test_constant_factor_column_raises_invalid_factor_model_error(self):
        """
        Kolom faktor konstan kolinear sempurna dengan intercept (design
        matrix rank-deficient) -- FactorRegressionService MENOLAK ini
        secara eksplisit (bukan diam-diam mengembalikan solusi
        minimum-norm least-squares yang non-unik seperti implementasi
        lama FF3 sebelum refactor).
        """
        from app.domain.exceptions.domain_exceptions import InvalidFactorModelError

        with pytest.raises(InvalidFactorModelError):
            FamaFrenchService.estimate(
                asset_excess_returns=_ASSET,
                market_excess_returns=_MARKET,
                smb_returns=[0.001] * 8,
                hml_returns=_HML,
            )
