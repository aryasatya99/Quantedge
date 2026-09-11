"""
Unit Tests: PortfolioMathService

SATU-SATUNYA sumber rumus covariance/correlation/expected return/
variance/volatility/Sharpe untuk Portfolio Theory -- reused oleh
PortfolioOptimizationService (lihat test_portfolio_optimization_service.py
untuk regression baseline yang membuktikan refactor tidak mengubah
perilaku optimizer). Semua expected value di sini dihitung tangan
(komentar) atau lewat np.cov/np.corrcoef langsung, TIDAK PERNAH
mengimpor internal PortfolioMathService untuk membuat expected value-nya.
"""

import numpy as np
import pytest

from app.domain.exceptions.domain_exceptions import InvalidPortfolioError
from app.domain.services.portfolio_math_service import PortfolioMathService

_TRADING_DAYS_PER_YEAR = 252

_TWO_ASSET_RETURNS = [
    [0.01, 0.02],
    [-0.01, 0.01],
    [0.02, -0.005],
    [0.005, 0.015],
    [-0.005, 0.0],
]


class TestCovarianceMatrix:
    def test_two_assets_matches_numpy_cov(self):
        cov = PortfolioMathService.covariance_matrix(_TWO_ASSET_RETURNS, annualize=False)

        expected = np.cov(np.array(_TWO_ASSET_RETURNS), rowvar=False)
        assert cov == pytest.approx(expected)

    def test_annualized_scales_by_252(self):
        cov_raw = PortfolioMathService.covariance_matrix(_TWO_ASSET_RETURNS, annualize=False)
        cov_annualized = PortfolioMathService.covariance_matrix(_TWO_ASSET_RETURNS, annualize=True)

        assert cov_annualized == pytest.approx(cov_raw * _TRADING_DAYS_PER_YEAR)

    def test_single_asset_returns_2d_matrix_not_scalar(self):
        """Regression: np.cov(..., rowvar=False) returns a 0-d scalar for
        one column, which crashed CVXPY quad_form -- must always be 2D."""
        single_asset_returns = [[0.01], [-0.01], [0.02], [0.005], [-0.005]]

        cov = PortfolioMathService.covariance_matrix(single_asset_returns, annualize=False)

        assert cov.shape == (1, 1)
        expected_variance = float(np.var([0.01, -0.01, 0.02, 0.005, -0.005], ddof=1))
        assert cov[0, 0] == pytest.approx(expected_variance)

    def test_constant_returns_asset_has_zero_variance(self):
        returns = [[0.01, 0.0], [-0.01, 0.0], [0.02, 0.0], [0.005, 0.0]]

        cov = PortfolioMathService.covariance_matrix(returns, annualize=False)

        assert cov[1, 1] == pytest.approx(0.0)
        assert cov[0, 1] == pytest.approx(0.0)  # Cov(X, constant) = 0 exactly

    def test_empty_returns_matrix_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.covariance_matrix([])

    def test_ragged_rows_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.covariance_matrix([[0.01, 0.02], [0.01]])

    def test_insufficient_observations_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.covariance_matrix([[0.01, 0.02]])

    def test_nan_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.covariance_matrix([[0.01, float("nan")], [0.02, 0.01]])

    def test_infinity_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.covariance_matrix([[0.01, float("inf")], [0.02, 0.01]])


class TestCorrelationMatrix:
    def test_matches_numpy_corrcoef_for_two_assets(self):
        cov = PortfolioMathService.covariance_matrix(_TWO_ASSET_RETURNS, annualize=False)

        correlation = PortfolioMathService.correlation_matrix(cov)

        expected = np.corrcoef(np.array(_TWO_ASSET_RETURNS), rowvar=False)
        assert correlation == pytest.approx(expected)

    def test_diagonal_is_always_exactly_one(self):
        cov = PortfolioMathService.covariance_matrix(_TWO_ASSET_RETURNS, annualize=False)

        correlation = PortfolioMathService.correlation_matrix(cov)

        assert correlation[0, 0] == 1.0
        assert correlation[1, 1] == 1.0

    def test_symmetric(self):
        cov = PortfolioMathService.covariance_matrix(_TWO_ASSET_RETURNS, annualize=False)

        correlation = PortfolioMathService.correlation_matrix(cov)

        assert correlation[0, 1] == pytest.approx(correlation[1, 0])

    def test_zero_variance_asset_produces_zero_not_nan(self):
        returns = [[0.01, 0.0], [-0.01, 0.0], [0.02, 0.0], [0.005, 0.0]]
        cov = PortfolioMathService.covariance_matrix(returns, annualize=False)

        correlation = PortfolioMathService.correlation_matrix(cov)

        assert correlation[0, 1] == 0.0
        assert correlation[1, 0] == 0.0
        assert correlation[1, 1] == 1.0  # diagonal still 1 even though variance is 0
        assert not np.any(np.isnan(correlation))


class TestExpectedReturns:
    def test_hand_calculated_mean_annualized(self):
        returns_array = np.array(_TWO_ASSET_RETURNS)

        result = PortfolioMathService.expected_returns(returns_array, annualize=True)

        expected = np.mean(returns_array, axis=0) * _TRADING_DAYS_PER_YEAR
        assert result == pytest.approx(expected)


class TestPortfolioExpectedReturn:
    def test_equal_weight_two_assets(self):
        weights = np.array([0.5, 0.5])
        expected_returns = np.array([0.1, 0.2])

        result = PortfolioMathService.portfolio_expected_return(weights, expected_returns)

        assert result == pytest.approx(0.15)

    def test_unequal_weights(self):
        weights = np.array([0.3, 0.7])
        expected_returns = np.array([0.1, 0.2])

        result = PortfolioMathService.portfolio_expected_return(weights, expected_returns)

        assert result == pytest.approx(0.3 * 0.1 + 0.7 * 0.2)

    def test_single_asset(self):
        weights = np.array([1.0])
        expected_returns = np.array([0.12])

        result = PortfolioMathService.portfolio_expected_return(weights, expected_returns)

        assert result == pytest.approx(0.12)


class TestPortfolioVarianceAndVolatility:
    def test_hand_calculated_two_asset_variance(self):
        # Cov = [[0.04, 0.01], [0.01, 0.09]], w=[0.5, 0.5]
        cov = np.array([[0.04, 0.01], [0.01, 0.09]])
        weights = np.array([0.5, 0.5])

        variance = PortfolioMathService.portfolio_variance(weights, cov)

        expected = float(weights @ cov @ weights)
        assert variance == pytest.approx(expected)
        assert variance == pytest.approx(0.0375)

        volatility = PortfolioMathService.portfolio_volatility(variance)
        assert volatility == pytest.approx(np.sqrt(0.0375))

    def test_tiny_negative_floating_point_noise_clamped_to_zero(self):
        # A near-singular covariance matrix (two assets with covariance
        # numerically indistinguishable from their own variance, off by
        # ~1e-10) combined with an offsetting weight vector produces a
        # wT*Cov*w that is hair-negative (~-2e-10) purely from
        # floating-point noise -- must be floored to 0, never leak
        # negative variance/NaN volatility.
        cov = np.array([[1.0, 1.000000000025], [1.000000000025, 1.0]])
        weights = np.array([1.0, -1.0])

        variance = PortfolioMathService.portfolio_variance(weights, cov)

        assert variance == 0.0
        volatility = PortfolioMathService.portfolio_volatility(variance)
        assert volatility == 0.0
        assert not np.isnan(volatility)

    def test_zero_variance_gives_zero_volatility(self):
        assert PortfolioMathService.portfolio_volatility(0.0) == 0.0


class TestSharpeRatio:
    def test_hand_calculated(self):
        result = PortfolioMathService.sharpe_ratio(
            portfolio_return=0.15, risk_free_rate=0.02, volatility=0.1
        )

        assert result == pytest.approx((0.15 - 0.02) / 0.1)

    def test_zero_volatility_returns_zero_not_division_error(self):
        result = PortfolioMathService.sharpe_ratio(
            portfolio_return=0.15, risk_free_rate=0.02, volatility=0.0
        )

        assert result == 0.0

    def test_negative_volatility_defensively_returns_zero(self):
        result = PortfolioMathService.sharpe_ratio(
            portfolio_return=0.15, risk_free_rate=0.02, volatility=-0.01
        )

        assert result == 0.0


class TestEvaluateEndToEnd:
    def test_equal_weight_two_assets_full_reconciliation(self):
        result = PortfolioMathService.evaluate(
            returns_matrix=_TWO_ASSET_RETURNS, weights=[0.5, 0.5], risk_free_rate=0.02
        )

        returns_array = np.array(_TWO_ASSET_RETURNS)
        expected_returns = np.mean(returns_array, axis=0) * _TRADING_DAYS_PER_YEAR
        cov = np.cov(returns_array, rowvar=False) * _TRADING_DAYS_PER_YEAR
        weights = np.array([0.5, 0.5])

        assert result.expected_return == pytest.approx(float(weights @ expected_returns))
        assert result.variance == pytest.approx(float(weights @ cov @ weights))
        assert result.volatility == pytest.approx(np.sqrt(result.variance))
        assert result.sharpe_ratio == pytest.approx(
            (result.expected_return - 0.02) / result.volatility
        )
        assert len(result.covariance_matrix) == 2
        assert len(result.correlation_matrix) == 2
        assert result.correlation_matrix[0][0] == 1.0

    def test_single_asset_full_allocation(self):
        single_asset_returns = [[0.01], [-0.01], [0.02], [0.005], [-0.005]]

        result = PortfolioMathService.evaluate(
            returns_matrix=single_asset_returns, weights=[1.0], risk_free_rate=0.0
        )

        assert result.expected_return == pytest.approx(
            np.mean([0.01, -0.01, 0.02, 0.005, -0.005]) * _TRADING_DAYS_PER_YEAR
        )
        assert result.correlation_matrix == [[1.0]]

    def test_empty_portfolio_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.evaluate(returns_matrix=[], weights=[], risk_free_rate=0.02)

    def test_weights_dimension_mismatch_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.evaluate(
                returns_matrix=_TWO_ASSET_RETURNS, weights=[1.0], risk_free_rate=0.02
            )

    def test_weights_not_summing_to_one_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.evaluate(
                returns_matrix=_TWO_ASSET_RETURNS, weights=[0.3, 0.3], risk_free_rate=0.02
            )

    def test_negative_weights_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.evaluate(
                returns_matrix=_TWO_ASSET_RETURNS, weights=[1.5, -0.5], risk_free_rate=0.02
            )

    def test_nan_weights_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.evaluate(
                returns_matrix=_TWO_ASSET_RETURNS,
                weights=[float("nan"), 1.0],
                risk_free_rate=0.02,
            )

    def test_infinite_weights_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.evaluate(
                returns_matrix=_TWO_ASSET_RETURNS,
                weights=[float("inf"), -float("inf") + 2],
                risk_free_rate=0.02,
            )

    def test_mismatched_covariance_dimensions_via_ragged_input_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.evaluate(
                returns_matrix=[[0.01, 0.02], [0.01]], weights=[0.5, 0.5], risk_free_rate=0.02
            )

    def test_insufficient_observations_rejected(self):
        with pytest.raises(InvalidPortfolioError):
            PortfolioMathService.evaluate(
                returns_matrix=[[0.01, 0.02]], weights=[0.5, 0.5], risk_free_rate=0.02
            )
