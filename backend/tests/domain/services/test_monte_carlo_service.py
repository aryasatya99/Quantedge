"""
Unit Tests: MonteCarloService
"""

import pytest

from app.domain.services.monte_carlo_service import MonteCarloService


class TestMonteCarloSimulation:
    def test_mean_final_price_matches_theoretical_expectation(self):
        """
        Untuk GBM, E[S(T)] = S(0) * e^(mu*T). Dengan sampel besar (10,000)
        dan random_seed tetap, hasil simulasi harus mendekati nilai ini.
        """
        result = MonteCarloService.simulate_gbm(
            initial_price=100,
            expected_return=0.08,
            volatility=0.20,
            time_horizon_years=1,
            num_simulations=10_000,
            random_seed=42,
        )
        theoretical_mean = 100 * (2.718281828 ** 0.08)
        assert result.mean_final_price == pytest.approx(theoretical_mean, abs=2.0)

    def test_median_less_than_mean_for_lognormal_distribution(self):
        """Distribusi lognormal (hasil GBM) selalu right-skewed: median < mean."""
        result = MonteCarloService.simulate_gbm(
            initial_price=100, expected_return=0.08, volatility=0.20,
            time_horizon_years=1, num_simulations=10_000, random_seed=42,
        )
        assert result.median_final_price < result.mean_final_price

    def test_percentile_5_less_than_percentile_95(self):
        result = MonteCarloService.simulate_gbm(
            initial_price=100, expected_return=0.08, volatility=0.20,
            time_horizon_years=1, num_simulations=10_000, random_seed=42,
        )
        assert result.percentile_5 < result.percentile_95

    def test_zero_volatility_produces_deterministic_result(self):
        """
        Dengan volatility mendekati nol, hasil simulasi harus SANGAT dekat
        dengan pertumbuhan deterministik S(0)*e^(mu*T), tanpa variasi acak.
        """
        result = MonteCarloService.simulate_gbm(
            initial_price=100, expected_return=0.05, volatility=0.0001,
            time_horizon_years=1, num_simulations=1_000, random_seed=42,
        )
        expected_price = 100 * (2.718281828 ** 0.05)
        assert result.mean_final_price == pytest.approx(expected_price, rel=0.01)

    def test_probability_of_loss_is_between_zero_and_one(self):
        result = MonteCarloService.simulate_gbm(
            initial_price=100, expected_return=0.08, volatility=0.20,
            time_horizon_years=1, num_simulations=10_000, random_seed=42,
        )
        assert 0 <= result.probability_of_loss <= 1

    def test_higher_volatility_widens_percentile_range(self):
        """Volatility lebih tinggi harus menghasilkan rentang persentil yang lebih lebar."""
        low_vol = MonteCarloService.simulate_gbm(
            initial_price=100, expected_return=0.08, volatility=0.10,
            time_horizon_years=1, num_simulations=10_000, random_seed=42,
        )
        high_vol = MonteCarloService.simulate_gbm(
            initial_price=100, expected_return=0.08, volatility=0.40,
            time_horizon_years=1, num_simulations=10_000, random_seed=42,
        )
        low_vol_range = low_vol.percentile_95 - low_vol.percentile_5
        high_vol_range = high_vol.percentile_95 - high_vol.percentile_5
        assert high_vol_range > low_vol_range
