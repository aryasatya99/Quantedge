"""
Use Case: CalculateKellyUseCase
"""

from app.application.dto.kelly_dto import CalculateKellyInput, CalculateKellyOutput
from app.domain.services.kelly_criterion_service import KellyCriterionService


class CalculateKellyUseCase:
    """Use case untuk menghitung Kelly Criterion (mode binary atau continuous)."""

    def execute(self, input_data: CalculateKellyInput) -> CalculateKellyOutput:
        if input_data.mode == "binary":
            result = KellyCriterionService.binary_kelly(
                win_probability=input_data.win_probability,
                win_loss_ratio=input_data.win_loss_ratio,
            )
        else:
            result = KellyCriterionService.continuous_kelly(
                expected_return=input_data.expected_return,
                variance=input_data.variance,
            )

        return CalculateKellyOutput(
            kelly_fraction=result.kelly_fraction,
            half_kelly_fraction=result.half_kelly_fraction,
            expected_growth_rate=result.expected_growth_rate,
        )
