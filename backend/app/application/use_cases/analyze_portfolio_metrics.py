"""
Use Case: AnalyzePortfolioMetricsUseCase

Mengevaluasi SATU portfolio dengan bobot yang SUDAH ditentukan caller
(expected return, variance, volatility, Sharpe ratio, covariance &
correlation matrix) -- TIDAK melakukan optimasi apa pun (lihat
OptimizePortfolioUseCase/GetEfficientFrontierUseCase untuk MENCARI
bobot optimal). Seluruh matematika didelegasikan ke PortfolioMathService
yang SUDAH ADA & di-reuse PortfolioOptimizationService -- TIDAK ADA
rumus kedua di sini.
"""

from app.application.dto.portfolio_theory_dto import (
    AnalyzePortfolioMetricsInput,
    AnalyzePortfolioMetricsOutput,
)
from app.domain.services.portfolio_math_service import PortfolioMathService


class AnalyzePortfolioMetricsUseCase:
    """Use case untuk evaluasi metrik portfolio dari bobot yang diberikan."""

    def execute(self, input_data: AnalyzePortfolioMetricsInput) -> AnalyzePortfolioMetricsOutput:
        result = PortfolioMathService.evaluate(
            returns_matrix=input_data.returns_matrix,
            weights=input_data.weights,
            risk_free_rate=input_data.risk_free_rate,
        )

        return AnalyzePortfolioMetricsOutput(
            expected_return=result.expected_return,
            variance=result.variance,
            volatility=result.volatility,
            sharpe_ratio=result.sharpe_ratio,
            covariance_matrix=result.covariance_matrix,
            correlation_matrix=result.correlation_matrix,
        )
