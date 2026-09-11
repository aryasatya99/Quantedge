"""
Unit Tests: ResearchInsightService

Deterministic, rule-based insight generation -- no LLM, no predictions,
no unsupported claims. Every assertion checks the insight text is a
direct, verifiable derivation of the input numbers.
"""

from app.domain.services.research_insight_service import ResearchInsightService


class TestBaseInsights:
    def test_positive_return_labeled_positive(self):
        insights = ResearchInsightService.generate(total_return=0.15, num_trades=0, win_rate=None)

        assert any("positive" in line and "15.00%" in line for line in insights)

    def test_negative_return_labeled_negative(self):
        insights = ResearchInsightService.generate(total_return=-0.08, num_trades=0, win_rate=None)

        assert any("negative" in line and "-8.00%" in line for line in insights)

    def test_zero_return_labeled_flat(self):
        insights = ResearchInsightService.generate(total_return=0.0, num_trades=0, win_rate=None)

        assert any("flat" in line for line in insights)

    def test_no_trades_reports_no_trades_line(self):
        insights = ResearchInsightService.generate(total_return=0.05, num_trades=0, win_rate=0.0)

        assert any("No trades were executed" in line for line in insights)

    def test_trades_present_reports_count_and_win_rate(self):
        insights = ResearchInsightService.generate(total_return=0.05, num_trades=4, win_rate=0.75)

        assert any("4 trade(s)" in line and "75.00%" in line for line in insights)


class TestFactorInsight:
    def test_factor_r_squared_included_when_provided(self):
        insights = ResearchInsightService.generate(
            total_return=0.05, num_trades=0, win_rate=None, factor_r_squared=0.42
        )

        assert any("42.00%" in line and "R²" in line for line in insights)

    def test_factor_insight_omitted_when_none(self):
        insights = ResearchInsightService.generate(
            total_return=0.05, num_trades=0, win_rate=None, factor_r_squared=None
        )

        assert not any("R²" in line for line in insights)


class TestMlComparisonInsight:
    def test_ml_outperformance_reported(self):
        insights = ResearchInsightService.generate(
            total_return=0.05,
            num_trades=0,
            win_rate=None,
            ml_return_difference=0.07,
        )

        assert any("outperformed" in line and "7.00%" in line for line in insights)

    def test_ml_underperformance_reported(self):
        insights = ResearchInsightService.generate(
            total_return=0.05,
            num_trades=0,
            win_rate=None,
            ml_return_difference=-0.03,
        )

        assert any("underperformed" in line and "3.00%" in line for line in insights)

    def test_ml_exact_tie_reported(self):
        insights = ResearchInsightService.generate(
            total_return=0.05,
            num_trades=0,
            win_rate=None,
            ml_return_difference=0.0,
        )

        assert any("matched" in line for line in insights)

    def test_ml_return_insight_omitted_when_none(self):
        insights = ResearchInsightService.generate(
            total_return=0.05, num_trades=0, win_rate=None, ml_return_difference=None
        )

        assert not any("baseline" in line for line in insights)

    def test_ml_better_sharpe_reported(self):
        insights = ResearchInsightService.generate(
            total_return=0.05,
            num_trades=0,
            win_rate=None,
            ml_sharpe_difference=0.5,
        )

        assert any("better risk-adjusted performance" in line for line in insights)

    def test_ml_worse_sharpe_reported(self):
        insights = ResearchInsightService.generate(
            total_return=0.05,
            num_trades=0,
            win_rate=None,
            ml_sharpe_difference=-0.5,
        )

        assert any("worse risk-adjusted performance" in line for line in insights)

    def test_ml_equal_sharpe_produces_no_sharpe_insight(self):
        insights = ResearchInsightService.generate(
            total_return=0.05,
            num_trades=0,
            win_rate=None,
            ml_sharpe_difference=0.0,
        )

        assert not any("risk-adjusted performance" in line for line in insights)


class TestDeterminism:
    def test_same_inputs_produce_identical_output(self):
        kwargs = dict(
            total_return=0.1,
            num_trades=3,
            win_rate=0.5,
            factor_r_squared=0.3,
            ml_return_difference=0.02,
            ml_sharpe_difference=0.1,
        )

        result_a = ResearchInsightService.generate(**kwargs)
        result_b = ResearchInsightService.generate(**kwargs)

        assert result_a == result_b

    def test_never_makes_predictive_claims(self):
        """Sanity check that no forward-looking/unsupported language appears."""
        insights = ResearchInsightService.generate(
            total_return=0.1,
            num_trades=2,
            win_rate=0.5,
            factor_r_squared=0.3,
            ml_return_difference=0.02,
            ml_sharpe_difference=0.1,
        )

        forbidden_phrases = ["will be profitable", "will rise", "will fall", "guarantees", "predict"]
        joined = " ".join(insights).lower()
        for phrase in forbidden_phrases:
            assert phrase not in joined
