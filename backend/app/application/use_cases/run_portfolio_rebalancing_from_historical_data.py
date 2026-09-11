"""
Use Case: RunPortfolioRebalancingFromHistoricalDataUseCase

Titik integrasi Portfolio Rebalancing <-> Historical Market Data infra.
TIDAK ADA fetch per-symbol baru di sini -- use case ini HANYA: (1)
meresolusi dates+returns_matrix N-symbol lewat
ResolveHistoricalPortfolioReturnsUseCase.execute_with_dates yang SUDAH
ADA (varian dengan tanggal dari use case yang SAMA dipakai Optimize/
EfficientFrontier/Metrics/Black-Litterman historical), lalu (2)
memanggil RunPortfolioRebalancingUseCase yang SUDAH ADA APA ADANYA --
SAMA PERSIS pola OptimizePortfolioFromHistoricalDataUseCase, hanya
sumber dates/returns_matrix-nya berbeda.

Kegagalan resolusi historis TIDAK melempar exception -- dikembalikan
sebagai status UNAVAILABLE + reason yang jelas, konsisten dengan pola
historical-data use case lain yang sudah ada.
"""

from app.application.dto.portfolio_theory_dto import (
    RunPortfolioRebalancingFromHistoricalDataInput,
    RunPortfolioRebalancingFromHistoricalDataOutput,
    RunPortfolioRebalancingInput,
)
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.application.use_cases.run_portfolio_rebalancing import RunPortfolioRebalancingUseCase
from app.domain.value_objects.analysis_availability import AnalysisAvailability


class RunPortfolioRebalancingFromHistoricalDataUseCase:
    """Use case untuk menjalankan simulasi rebalancing dari daftar symbol + rentang tanggal."""

    def __init__(
        self,
        resolve_historical_portfolio_returns_use_case: ResolveHistoricalPortfolioReturnsUseCase,
        run_portfolio_rebalancing_use_case: RunPortfolioRebalancingUseCase | None = None,
    ) -> None:
        self._resolve_historical_portfolio_returns_use_case = (
            resolve_historical_portfolio_returns_use_case
        )
        self._run_portfolio_rebalancing_use_case = (
            run_portfolio_rebalancing_use_case or RunPortfolioRebalancingUseCase()
        )

    async def execute(
        self, input_data: RunPortfolioRebalancingFromHistoricalDataInput
    ) -> RunPortfolioRebalancingFromHistoricalDataOutput:
        resolution = await self._resolve_historical_portfolio_returns_use_case.execute_with_dates(
            symbols=input_data.symbols,
            start_date=input_data.start_date,
            end_date=input_data.end_date,
        )
        if resolution.returns_matrix is None or resolution.dates is None:
            return RunPortfolioRebalancingFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=resolution.reason,
                observations_used=resolution.observations_used,
            )

        if len(input_data.target_weights) != len(input_data.symbols):
            return RunPortfolioRebalancingFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"target_weights has {len(input_data.target_weights)} entries but "
                    f"{len(input_data.symbols)} symbols were requested -- must match 1:1 in "
                    "the same order."
                ),
                observations_used=resolution.observations_used,
            )

        if input_data.initial_weights is not None and len(input_data.initial_weights) != len(
            input_data.symbols
        ):
            return RunPortfolioRebalancingFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"initial_weights has {len(input_data.initial_weights)} entries but "
                    f"{len(input_data.symbols)} symbols were requested -- must match 1:1 in "
                    "the same order."
                ),
                observations_used=resolution.observations_used,
            )

        result = self._run_portfolio_rebalancing_use_case.execute(
            RunPortfolioRebalancingInput(
                dates=resolution.dates,
                returns_matrix=resolution.returns_matrix,
                target_weights=input_data.target_weights,
                mode=input_data.mode,
                frequency=input_data.frequency,
                threshold=input_data.threshold,
                initial_weights=input_data.initial_weights,
                initial_capital=input_data.initial_capital,
                transaction_cost_pct=input_data.transaction_cost_pct,
                slippage_pct=input_data.slippage_pct,
                spread_cost_pct=input_data.spread_cost_pct,
                fixed_fee=input_data.fixed_fee,
            )
        )

        return RunPortfolioRebalancingFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=resolution.observations_used,
        )
