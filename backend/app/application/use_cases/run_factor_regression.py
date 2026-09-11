"""
Use Case: RunFactorRegressionUseCase
"""

from app.application.dto.portfolio_theory_dto import (
    RunFactorRegressionInput,
    RunFactorRegressionOutput,
)
from app.domain.services.factor_regression_service import FactorRegressionService


class RunFactorRegressionUseCase:
    """Use case untuk menjalankan regresi Generic Multi-Factor Model."""

    def execute(self, input_data: RunFactorRegressionInput) -> RunFactorRegressionOutput:
        result = FactorRegressionService.regress(
            asset_returns=input_data.asset_returns,
            factor_returns=input_data.factor_returns,
        )

        return RunFactorRegressionOutput(
            alpha=result.alpha,
            factor_loadings=result.factor_loadings,
            residuals=result.residuals,
            predicted_returns=result.predicted_returns,
            r_squared=result.r_squared,
            adjusted_r_squared=result.adjusted_r_squared,
        )
