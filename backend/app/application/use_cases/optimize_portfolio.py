"""
Use Case: OptimizePortfolioUseCase
"""

from app.application.dto.portfolio_theory_dto import (
    OptimizePortfolioInput,
    OptimizePortfolioOutput,
)
from app.domain.services.portfolio_optimization_service import PortfolioOptimizationService


class OptimizePortfolioUseCase:
    """Use case untuk mencari bobot portfolio optimal (Min Variance / Max Sharpe)."""

    def execute(self, input_data: OptimizePortfolioInput) -> OptimizePortfolioOutput:
        if input_data.optimization_type == "max_sharpe":
            result = PortfolioOptimizationService.maximum_sharpe_portfolio(
                input_data.returns_matrix, input_data.risk_free_rate
            )
        elif input_data.optimization_type == "risk_parity":
            result = PortfolioOptimizationService.risk_parity_portfolio(
                input_data.returns_matrix
            )
        else:
            result = PortfolioOptimizationService.minimum_variance_portfolio(
                input_data.returns_matrix
            )

        return OptimizePortfolioOutput(
            weights=result.weights,
            expected_return=result.expected_return,
            volatility=result.volatility,
            sharpe_ratio=result.sharpe_ratio,
            risk_contributions=result.risk_contributions,
            normalized_risk_contributions=result.normalized_risk_contributions,
        )
