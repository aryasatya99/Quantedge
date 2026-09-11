"""
Use Case: GetEfficientFrontierUseCase
"""

from app.application.dto.portfolio_theory_dto import (
    EfficientFrontierInput,
    EfficientFrontierPointOutput,
)
from app.domain.services.portfolio_optimization_service import PortfolioOptimizationService


class GetEfficientFrontierUseCase:
    """Use case untuk membangun kurva Efficient Frontier."""

    def execute(self, input_data: EfficientFrontierInput) -> list[EfficientFrontierPointOutput]:
        points = PortfolioOptimizationService.efficient_frontier(
            input_data.returns_matrix, input_data.num_points
        )
        return [
            EfficientFrontierPointOutput(
                target_return=p.target_return,
                volatility=p.volatility,
                weights=p.weights,
            )
            for p in points
        ]
