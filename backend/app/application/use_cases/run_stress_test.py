"""
Use Case: RunStressTestUseCase
"""

from app.application.dto.risk_analytics_dto import StressTestOutput
from app.domain.services.stress_testing_service import StressTestingService


class RunStressTestUseCase:
    """Use case untuk menjalankan seluruh skenario stress test historis."""

    def execute(self, portfolio_value: float) -> list[StressTestOutput]:
        results = StressTestingService.run_all_historical_scenarios(portfolio_value)
        return [
            StressTestOutput(
                scenario=r.scenario,
                price_shock_percent=r.price_shock_percent,
                portfolio_value_before=r.portfolio_value_before,
                portfolio_value_after=r.portfolio_value_after,
                absolute_loss=r.absolute_loss,
                percent_loss=r.percent_loss,
            )
            for r in results
        ]
