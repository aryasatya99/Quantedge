"""
Use Case: CalculateVarUseCase
"""

from app.application.dto.risk_analytics_dto import CalculateVarInput, CalculateVarOutput
from app.domain.services.risk_analytics_service import RiskAnalyticsService


class CalculateVarUseCase:
    """Use case untuk menghitung berbagai metrik Value at Risk."""

    def execute(self, input_data: CalculateVarInput) -> CalculateVarOutput:
        historical = RiskAnalyticsService.historical_var(
            input_data.returns, input_data.confidence_level
        )
        parametric = RiskAnalyticsService.parametric_var(
            input_data.returns, input_data.confidence_level
        )
        cvar = RiskAnalyticsService.conditional_var(
            input_data.returns, input_data.confidence_level
        )

        return CalculateVarOutput(
            historical_var=historical,
            parametric_var=parametric,
            conditional_var=cvar,
        )
