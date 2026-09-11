"""
Use Case: RunBlackLittermanFromHistoricalDataUseCase

Titik integrasi RunBlackLittermanUseCase <-> Historical Market Data
infra. TIDAK ADA kalkulasi Black-Litterman baru di sini -- use case
ini HANYA: (1) meresolusi returns_matrix N-symbol lewat
ResolveHistoricalPortfolioReturnsUseCase yang SUDAH ADA (SAMA PERSIS
dipakai POST /portfolio-theory/optimize/historical), lalu (2)
memanggil RunBlackLittermanUseCase yang SUDAH ADA APA ADANYA.

`equilibrium_weights` TETAP harus disuplai caller secara eksplisit --
TIDAK ADA sumber market-cap riil di aplikasi ini (lihat
BlackLittermanService docstring).

Kegagalan resolusi historis TIDAK melempar exception -- dikembalikan
sebagai status UNAVAILABLE + reason yang jelas, konsisten dengan pola
historical-data use case lain yang sudah ada.
"""

from app.application.dto.portfolio_theory_dto import (
    RunBlackLittermanFromHistoricalDataInput,
    RunBlackLittermanFromHistoricalDataOutput,
    RunBlackLittermanInput,
)
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.application.use_cases.run_black_litterman import RunBlackLittermanUseCase
from app.domain.value_objects.analysis_availability import AnalysisAvailability


class RunBlackLittermanFromHistoricalDataUseCase:
    """Use case untuk menjalankan Black-Litterman dari daftar symbol + rentang tanggal."""

    def __init__(
        self,
        resolve_historical_portfolio_returns_use_case: ResolveHistoricalPortfolioReturnsUseCase,
        run_black_litterman_use_case: RunBlackLittermanUseCase | None = None,
    ) -> None:
        self._resolve_historical_portfolio_returns_use_case = (
            resolve_historical_portfolio_returns_use_case
        )
        self._run_black_litterman_use_case = run_black_litterman_use_case or RunBlackLittermanUseCase()

    async def execute(
        self, input_data: RunBlackLittermanFromHistoricalDataInput
    ) -> RunBlackLittermanFromHistoricalDataOutput:
        resolution = await self._resolve_historical_portfolio_returns_use_case.execute(
            symbols=input_data.symbols,
            start_date=input_data.start_date,
            end_date=input_data.end_date,
        )
        if resolution.returns_matrix is None:
            return RunBlackLittermanFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=resolution.reason,
                observations_used=resolution.observations_used,
            )

        result = self._run_black_litterman_use_case.execute(
            RunBlackLittermanInput(
                symbols=input_data.symbols,
                returns_matrix=resolution.returns_matrix,
                equilibrium_weights=input_data.equilibrium_weights,
                views=input_data.views,
                risk_aversion=input_data.risk_aversion,
                tau=input_data.tau,
                optimization_type=input_data.optimization_type,
                risk_free_rate=input_data.risk_free_rate,
            )
        )

        return RunBlackLittermanFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=resolution.observations_used,
        )
