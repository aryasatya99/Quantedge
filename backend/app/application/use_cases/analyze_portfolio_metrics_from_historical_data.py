"""
Use Case: AnalyzePortfolioMetricsFromHistoricalDataUseCase

Titik integrasi Portfolio Metrics <-> Historical Market Data infra.
TIDAK ADA kalkulasi baru di sini -- use case ini HANYA: (1) meresolusi
returns_matrix N-symbol lewat ResolveHistoricalPortfolioReturnsUseCase
yang SUDAH ADA (SAMA dipakai Optimize/EfficientFrontier historical),
lalu (2) memanggil AnalyzePortfolioMetricsUseCase yang SUDAH ADA APA
ADANYA (yang memanggil PortfolioMathService yang sudah ada) -- SAMA
PERSIS alur raw-array POST /portfolio-theory/metrics, hanya sumber
returns_matrix-nya berbeda. `weights` TETAP disuplai caller (bobot
portfolio yang ingin DIEVALUASI, BUKAN dicari -- beda dari Optimize/
EfficientFrontier).

Kegagalan resolusi historis TIDAK melempar exception -- dikembalikan
sebagai status UNAVAILABLE + reason yang jelas.
"""

from app.application.dto.portfolio_theory_dto import (
    AnalyzePortfolioMetricsFromHistoricalDataInput,
    AnalyzePortfolioMetricsFromHistoricalDataOutput,
    AnalyzePortfolioMetricsInput,
)
from app.application.use_cases.analyze_portfolio_metrics import AnalyzePortfolioMetricsUseCase
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability


class AnalyzePortfolioMetricsFromHistoricalDataUseCase:
    """Use case untuk evaluasi metrik portfolio dari daftar symbol + rentang tanggal + bobot."""

    def __init__(
        self,
        resolve_historical_portfolio_returns_use_case: ResolveHistoricalPortfolioReturnsUseCase,
        analyze_portfolio_metrics_use_case: AnalyzePortfolioMetricsUseCase | None = None,
    ) -> None:
        self._resolve_historical_portfolio_returns_use_case = (
            resolve_historical_portfolio_returns_use_case
        )
        self._analyze_portfolio_metrics_use_case = (
            analyze_portfolio_metrics_use_case or AnalyzePortfolioMetricsUseCase()
        )

    async def execute(
        self, input_data: AnalyzePortfolioMetricsFromHistoricalDataInput
    ) -> AnalyzePortfolioMetricsFromHistoricalDataOutput:
        resolution = await self._resolve_historical_portfolio_returns_use_case.execute(
            symbols=input_data.symbols,
            start_date=input_data.start_date,
            end_date=input_data.end_date,
        )
        if resolution.returns_matrix is None:
            return AnalyzePortfolioMetricsFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=resolution.reason,
                observations_used=resolution.observations_used,
            )

        if len(input_data.weights) != len(input_data.symbols):
            return AnalyzePortfolioMetricsFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"weights has {len(input_data.weights)} entries but {len(input_data.symbols)} "
                    "symbols were requested -- must match 1:1 in the same order."
                ),
                observations_used=resolution.observations_used,
            )

        result = self._analyze_portfolio_metrics_use_case.execute(
            AnalyzePortfolioMetricsInput(
                returns_matrix=resolution.returns_matrix,
                weights=input_data.weights,
                risk_free_rate=input_data.risk_free_rate,
            )
        )

        return AnalyzePortfolioMetricsFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=resolution.observations_used,
        )
