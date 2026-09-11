"""
Use Case: EstimateFamaFrenchFiveFactorUseCase
"""

from app.application.dto.fama_french_dto import (
    EstimateFamaFrenchFiveFactorInput,
    EstimateFamaFrenchFiveFactorOutput,
)
from app.domain.services.fama_french_five_factor_service import FamaFrenchFiveFactorService


class EstimateFamaFrenchFiveFactorUseCase:
    """Use case untuk menjalankan estimasi Fama-French 5-Factor Model."""

    def execute(
        self, input_data: EstimateFamaFrenchFiveFactorInput
    ) -> EstimateFamaFrenchFiveFactorOutput:
        result = FamaFrenchFiveFactorService.estimate(
            asset_excess_returns=input_data.asset_excess_returns,
            market_excess_returns=input_data.market_excess_returns,
            smb_returns=input_data.smb_returns,
            hml_returns=input_data.hml_returns,
            rmw_returns=input_data.rmw_returns,
            cma_returns=input_data.cma_returns,
        )

        return EstimateFamaFrenchFiveFactorOutput(
            alpha=result.alpha,
            beta_market=result.beta_market,
            beta_smb=result.beta_smb,
            beta_hml=result.beta_hml,
            beta_rmw=result.beta_rmw,
            beta_cma=result.beta_cma,
            residuals=result.residuals,
            predicted_returns=result.predicted_returns,
            r_squared=result.r_squared,
            adjusted_r_squared=result.adjusted_r_squared,
        )
