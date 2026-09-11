"""
Use Case: AnalyzeCapmUseCase
"""

from app.application.dto.portfolio_theory_dto import AnalyzeCapmInput, AnalyzeCapmOutput
from app.domain.services.capm_service import CAPMService


class AnalyzeCapmUseCase:
    """Use case untuk menjalankan analisis CAPM."""

    def execute(self, input_data: AnalyzeCapmInput) -> AnalyzeCapmOutput:
        result = CAPMService.analyze(
            asset_returns=input_data.asset_returns,
            market_returns=input_data.market_returns,
            risk_free_rate=input_data.risk_free_rate,
        )
        return AnalyzeCapmOutput(
            beta=result.beta,
            expected_return=result.expected_return,
            alpha=result.alpha,
        )
