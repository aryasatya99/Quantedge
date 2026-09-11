"""
Use Case: RunStressTestFromHistoricalDataUseCase

Titik integrasi RunStressTestUseCase (Milestone 3) <-> Historical
Market Data infra. TIDAK ADA skenario/shock baru di sini -- use case
ini HANYA menurunkan `portfolio_value` dari harga penutupan RIIL
PALING BARU dalam rentang tanggal yang diminta (`shares * last_close`,
lewat GetHistoricalMarketDataUseCase yang SUDAH ADA, infra yang sama
dipakai CAPM/Fama-French/Backtest/Research historical), lalu memanggil
RunStressTestUseCase yang SUDAH ADA APA ADANYA -- StressTestingService
(skenario 2008/COVID/dot-com/flash crash, persentase shock historis
TETAP) TIDAK diubah/diduplikasi sama sekali.

Kegagalan resolusi historis (mis. Massive rate limit/auth/network,
symbol tidak valid, tidak ada bar sama sekali) TIDAK melempar
exception -- dikembalikan sebagai status UNAVAILABLE + reason yang
jelas, konsisten dengan pola CAPM/Fama-French/VaR/Monte Carlo
historical-data use case yang sudah ada.
"""

from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.dto.risk_analytics_dto import (
    RunStressTestFromHistoricalDataInput,
    RunStressTestFromHistoricalDataOutput,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_stress_test import RunStressTestUseCase
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.value_objects.analysis_availability import AnalysisAvailability


class RunStressTestFromHistoricalDataUseCase:
    """Use case untuk menjalankan stress test dengan portfolio_value diturunkan dari harga historis riil."""

    def __init__(
        self,
        get_historical_market_data_use_case: GetHistoricalMarketDataUseCase,
        run_stress_test_use_case: RunStressTestUseCase | None = None,
    ) -> None:
        self._get_historical_market_data_use_case = get_historical_market_data_use_case
        self._run_stress_test_use_case = run_stress_test_use_case or RunStressTestUseCase()

    async def execute(
        self, input_data: RunStressTestFromHistoricalDataInput
    ) -> RunStressTestFromHistoricalDataOutput:
        try:
            prices_result = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError as exc:
            return RunStressTestFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
            )

        bars = prices_result.bars
        if not bars:
            return RunStressTestFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"No historical observations available for {input_data.symbol} in the "
                    "requested range -- at least 1 is required to derive a real portfolio value."
                ),
                observations_used=0,
            )

        last_close = float(bars[-1].close)
        portfolio_value = input_data.shares * last_close

        results = self._run_stress_test_use_case.execute(portfolio_value)

        return RunStressTestFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=results,
            reason=None,
            observations_used=len(bars),
            last_close=last_close,
            portfolio_value=portfolio_value,
        )
