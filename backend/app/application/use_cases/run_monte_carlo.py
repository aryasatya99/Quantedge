"""
Use Case: RunMonteCarloUseCase
"""

from app.application.dto.risk_analytics_dto import RunMonteCarloInput, RunMonteCarloOutput
from app.domain.services.monte_carlo_service import MonteCarloService


class RunMonteCarloUseCase:
    """Use case untuk menjalankan simulasi Monte Carlo GBM."""

    def execute(self, input_data: RunMonteCarloInput) -> RunMonteCarloOutput:
        result = MonteCarloService.simulate_gbm(
            initial_price=input_data.initial_price,
            expected_return=input_data.expected_return,
            volatility=input_data.volatility,
            time_horizon_years=input_data.time_horizon_years,
            num_simulations=input_data.num_simulations,
        )

        return RunMonteCarloOutput(
            mean_final_price=result.mean_final_price,
            median_final_price=result.median_final_price,
            percentile_5=result.percentile_5,
            percentile_95=result.percentile_95,
            var_95=result.var_95,
            probability_of_loss=result.probability_of_loss,
        )
