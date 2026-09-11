"""
Use Case: OptimizePortfolioFromHistoricalDataUseCase

Titik integrasi Portfolio Optimization <-> Historical Market Data
infra. TIDAK ADA engine optimasi baru di sini -- use case ini HANYA:
(1) meresolusi returns_matrix N-symbol lewat
ResolveHistoricalPortfolioReturnsUseCase yang SUDAH ADA, lalu (2)
memanggil OptimizePortfolioUseCase yang SUDAH ADA APA ADANYA (yang
memanggil PortfolioOptimizationService/CVXPY yang sudah ada, TIDAK
diubah) -- SAMA PERSIS alur raw-array POST /portfolio-theory/optimize,
hanya sumber returns_matrix-nya berbeda.

Kegagalan resolusi historis TIDAK melempar exception -- dikembalikan
sebagai status UNAVAILABLE + reason yang jelas, konsisten dengan pola
historical-data use case lain yang sudah ada.
"""

from app.application.dto.portfolio_theory_dto import (
    OptimizePortfolioFromHistoricalDataInput,
    OptimizePortfolioFromHistoricalDataOutput,
    OptimizePortfolioInput,
)
from app.application.use_cases.optimize_portfolio import OptimizePortfolioUseCase
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability


class OptimizePortfolioFromHistoricalDataUseCase:
    """Use case untuk mencari bobot portfolio optimal dari daftar symbol + rentang tanggal."""

    def __init__(
        self,
        resolve_historical_portfolio_returns_use_case: ResolveHistoricalPortfolioReturnsUseCase,
        optimize_portfolio_use_case: OptimizePortfolioUseCase | None = None,
    ) -> None:
        self._resolve_historical_portfolio_returns_use_case = (
            resolve_historical_portfolio_returns_use_case
        )
        self._optimize_portfolio_use_case = optimize_portfolio_use_case or OptimizePortfolioUseCase()

    async def execute(
        self, input_data: OptimizePortfolioFromHistoricalDataInput
    ) -> OptimizePortfolioFromHistoricalDataOutput:
        resolution = await self._resolve_historical_portfolio_returns_use_case.execute(
            symbols=input_data.symbols,
            start_date=input_data.start_date,
            end_date=input_data.end_date,
        )
        if resolution.returns_matrix is None:
            return OptimizePortfolioFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=resolution.reason,
                observations_used=resolution.observations_used,
            )

        result = self._optimize_portfolio_use_case.execute(
            OptimizePortfolioInput(
                returns_matrix=resolution.returns_matrix,
                optimization_type=input_data.optimization_type,
                risk_free_rate=input_data.risk_free_rate,
            )
        )

        return OptimizePortfolioFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=resolution.observations_used,
        )
