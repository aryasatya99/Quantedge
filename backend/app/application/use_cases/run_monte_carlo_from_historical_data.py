"""
Use Case: RunMonteCarloFromHistoricalDataUseCase

Titik integrasi Monte Carlo (GBM) <-> Historical Market Data infra.
TIDAK ADA simulasi baru di sini -- use case ini HANYA menurunkan TIGA
parameter GBM yang sebelumnya harus disuplai manual (initial_price,
expected_return, volatility) dari data historis RIIL, lalu memanggil
RunMonteCarloUseCase yang SUDAH ADA (yang memanggil MonteCarloService
yang sudah ada) apa adanya -- formula GBM itu sendiri TIDAK diubah.

PENURUNAN PARAMETER (bukan data yang dikarang -- statistik apa adanya
dari return riil):
- initial_price = close bar historis PALING BARU dalam rentang yang
  diminta (harga riil terakhir yang tersedia, bukan asumsi).
- expected_return/volatility HARUS diannualisasi karena formula GBM
  yang sudah ada (MonteCarloService.simulate_gbm) mengasumsikan mu/sigma
  tahunan lewat dt=time_horizon_years/num_steps (lihat drift/diffusion
  di service tsb) -- ini KEBUTUHAN MATEMATIS formula yang sudah ada,
  BUKAN metodologi baru. Konvensi annualisasi yang dipakai SAMA PERSIS
  dengan yang sudah ada di BacktestingService (annualized_volatility =
  std * sqrt(252)); mu diannualisasi aritmetik (mean * 252), konvensi
  standar untuk parameter drift GBM (BEDA dari CAGR yang dipakai
  BacktestingService untuk annualized_return -- CAGR tidak sesuai untuk
  parameter mu SDE GBM).

DUA PANGGILAN HISTORICAL-DATA INFRA (GetReturnSeriesUseCase untuk
return, GetHistoricalMarketDataUseCase untuk harga) DIJALANKAN
BERURUTAN (bukan asyncio.gather -- SQLAlchemy AsyncSession per-request
TIDAK aman dipakai oleh >1 coroutine konkuren pada session yang sama,
lihat https://sqlalche.me/e/20/isce -- menjalankan keduanya lewat
asyncio.gather pernah menyebabkan IllegalStateChangeError/
InvalidRequestError di endpoint historis lain yang berbagi
AsyncSession yang sama). Untuk symbol+rentang yang SAMA, panggilan
KEDUA tetap otomatis kena request-coalescing (_in_flight singleflight)
yang SUDAH ADA di GetHistoricalMarketDataUseCase begitu panggilan
pertama mengisi cache (upsert) -- TIDAK memicu 2 panggilan upstream
Massive terpisah dalam praktik (dibuktikan test), hanya TIDAK
dieksekusi konkuren pada level asyncio task.

Kegagalan resolusi historis TIDAK melempar exception -- dikembalikan
sebagai status UNAVAILABLE + reason, konsisten dengan pola CAPM/Factor
Model/Fama-French historical-data use case.
"""

import numpy as np

from app.application.dto.historical_market_data_dto import (
    GetHistoricalPricesInput,
    GetReturnSeriesInput,
)
from app.application.dto.risk_analytics_dto import (
    RunMonteCarloFromHistoricalDataInput,
    RunMonteCarloFromHistoricalDataOutput,
    RunMonteCarloInput,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.run_monte_carlo import RunMonteCarloUseCase
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.value_objects.analysis_availability import AnalysisAvailability

# Sama dengan _MIN_ALIGNED_OBSERVATIONS yang sudah dipakai
# AnalyzeCapmFromHistoricalDataUseCase.
_MIN_OBSERVATIONS = 2
_TRADING_DAYS_PER_YEAR = 252


class RunMonteCarloFromHistoricalDataUseCase:
    """Use case untuk menjalankan simulasi Monte Carlo GBM dari symbol + rentang tanggal."""

    def __init__(
        self,
        get_return_series_use_case: GetReturnSeriesUseCase,
        get_historical_market_data_use_case: GetHistoricalMarketDataUseCase,
    ) -> None:
        self._get_return_series_use_case = get_return_series_use_case
        self._get_historical_market_data_use_case = get_historical_market_data_use_case

    async def execute(
        self, input_data: RunMonteCarloFromHistoricalDataInput
    ) -> RunMonteCarloFromHistoricalDataOutput:
        try:
            return_series = await self._get_return_series_use_case.execute(
                GetReturnSeriesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
            prices_result = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError as exc:
            return RunMonteCarloFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
                initial_price=None,
                expected_return=None,
                volatility=None,
            )

        if len(return_series.returns) < _MIN_OBSERVATIONS or not prices_result.bars:
            return RunMonteCarloFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(return_series.returns)} historical return observation(s) "
                    f"available for {input_data.symbol} in the requested range -- at least "
                    f"{_MIN_OBSERVATIONS} are required for Monte Carlo simulation."
                ),
                observations_used=len(return_series.returns),
                initial_price=None,
                expected_return=None,
                volatility=None,
            )

        returns_array = np.array(return_series.returns)
        expected_return = float(np.mean(returns_array)) * _TRADING_DAYS_PER_YEAR
        volatility = float(np.std(returns_array, ddof=1)) * np.sqrt(_TRADING_DAYS_PER_YEAR)
        initial_price = prices_result.bars[-1].close

        monte_carlo_output = RunMonteCarloUseCase().execute(
            RunMonteCarloInput(
                initial_price=initial_price,
                expected_return=expected_return,
                volatility=volatility,
                time_horizon_years=input_data.time_horizon_years,
                num_simulations=input_data.num_simulations,
            )
        )

        return RunMonteCarloFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=monte_carlo_output,
            reason=None,
            observations_used=len(return_series.returns),
            initial_price=initial_price,
            expected_return=expected_return,
            volatility=volatility,
        )
