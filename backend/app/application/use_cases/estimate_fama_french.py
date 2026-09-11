"""
Use Case: EstimateFamaFrenchUseCase
"""

from app.application.dto.fama_french_dto import (
    EstimateFamaFrenchInput,
    EstimateFamaFrenchOutput,
)
from app.domain.services.fama_french_service import FamaFrenchService


class EstimateFamaFrenchUseCase:
    """Use case untuk mengestimasi Fama-French 3-Factor Model."""

    def execute(self, input_data: EstimateFamaFrenchInput) -> EstimateFamaFrenchOutput:
        result = FamaFrenchService.estimate(
            asset_excess_returns=input_data.asset_excess_returns,
            market_excess_returns=input_data.market_excess_returns,
            smb_returns=input_data.smb_returns,
            hml_returns=input_data.hml_returns,
        )
        return EstimateFamaFrenchOutput(
            alpha=result.alpha,
            beta_market=result.beta_market,
            beta_smb=result.beta_smb,
            beta_hml=result.beta_hml,
            residuals=result.residuals,
            predicted_returns=result.predicted_returns,
            r_squared=result.r_squared,
            adjusted_r_squared=result.adjusted_r_squared,
        )
