"""
Unit Tests: StressTestingService
"""

import pytest

from app.domain.services.stress_testing_service import StressScenario, StressTestingService


class TestApplyStressScenario:
    def test_negative_shock_reduces_portfolio_value(self):
        result = StressTestingService.apply_stress_scenario(100_000, -0.20, "test_scenario")
        assert result.portfolio_value_after == pytest.approx(80_000)
        assert result.absolute_loss == pytest.approx(20_000)
        assert result.percent_loss == pytest.approx(0.20)

    def test_positive_shock_increases_portfolio_value(self):
        result = StressTestingService.apply_stress_scenario(100_000, 0.10, "test_scenario")
        assert result.portfolio_value_after == pytest.approx(110_000)
        assert result.absolute_loss == pytest.approx(-10_000)

    def test_zero_shock_leaves_value_unchanged(self):
        result = StressTestingService.apply_stress_scenario(100_000, 0.0, "test_scenario")
        assert result.portfolio_value_after == pytest.approx(100_000)
        assert result.absolute_loss == pytest.approx(0)


class TestHistoricalScenarios:
    def test_run_all_historical_scenarios_returns_four_results(self):
        results = StressTestingService.run_all_historical_scenarios(100_000)
        assert len(results) == 4

    def test_all_historical_scenarios_result_in_losses(self):
        """Semua skenario historis yang kita definisikan adalah skenario penurunan pasar."""
        results = StressTestingService.run_all_historical_scenarios(100_000)
        for result in results:
            assert result.absolute_loss > 0

    def test_financial_crisis_2008_has_largest_impact(self):
        """2008 Financial Crisis (-50%) seharusnya jadi skenario dengan dampak terbesar."""
        results = StressTestingService.run_all_historical_scenarios(100_000)
        max_loss_result = max(results, key=lambda r: r.absolute_loss)
        assert max_loss_result.scenario == StressScenario.FINANCIAL_CRISIS_2008.value

    def test_custom_scenario_raises_error_for_predefined_lookup(self):
        with pytest.raises(ValueError):
            StressTestingService.get_scenario_shock(StressScenario.CUSTOM)
