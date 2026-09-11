"""
Use Case: GetEfficientFrontierFromHistoricalDataUseCase

Titik integrasi Efficient Frontier <-> Historical Market Data infra.
TIDAK ADA engine optimasi baru di sini -- use case ini HANYA: (1)
meresolusi returns_matrix N-symbol lewat
ResolveHistoricalPortfolioReturnsUseCase yang SUDAH ADA (SAMA dipakai
OptimizePortfolioFromHistoricalDataUseCase), lalu (2) memanggil
GetEfficientFrontierUseCase yang SUDAH ADA APA ADANYA -- SAMA PERSIS
alur raw-array POST /portfolio-theory/efficient-frontier, hanya sumber
returns_matrix-nya berbeda.

Kegagalan resolusi historis TIDAK melempar exception -- dikembalikan
sebagai status UNAVAILABLE + reason yang jelas.
"""

from app.application.dto.portfolio_theory_dto import (
    EfficientFrontierFromHistoricalDataInput,
    EfficientFrontierFromHistoricalDataOutput,
    EfficientFrontierInput,
)
from app.application.use_cases.get_efficient_frontier import GetEfficientFrontierUseCase
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability


class GetEfficientFrontierFromHistoricalDataUseCase:
    """Use case untuk membangun kurva Efficient Frontier dari daftar symbol + rentang tanggal."""

    def __init__(
        self,
        resolve_historical_portfolio_returns_use_case: ResolveHistoricalPortfolioReturnsUseCase,
        get_efficient_frontier_use_case: GetEfficientFrontierUseCase | None = None,
    ) -> None:
        self._resolve_historical_portfolio_returns_use_case = (
            resolve_historical_portfolio_returns_use_case
        )
        self._get_efficient_frontier_use_case = (
            get_efficient_frontier_use_case or GetEfficientFrontierUseCase()
        )

    async def execute(
        self, input_data: EfficientFrontierFromHistoricalDataInput
    ) -> EfficientFrontierFromHistoricalDataOutput:
        resolution = await self._resolve_historical_portfolio_returns_use_case.execute(
            symbols=input_data.symbols,
            start_date=input_data.start_date,
            end_date=input_data.end_date,
        )
        if resolution.returns_matrix is None:
            return EfficientFrontierFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=resolution.reason,
                observations_used=resolution.observations_used,
            )

        result = self._get_efficient_frontier_use_case.execute(
            EfficientFrontierInput(
                returns_matrix=resolution.returns_matrix,
                num_points=input_data.num_points,
            )
        )

        return EfficientFrontierFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=resolution.observations_used,
        )
