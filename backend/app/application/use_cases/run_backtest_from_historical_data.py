"""
Use Case: RunBacktestFromHistoricalDataUseCase

Titik integrasi Backtest (Moving Average Crossover bawaan) <->
Historical Market Data infra. TIDAK ADA engine backtesting baru di
sini -- use case ini HANYA: (1) mengambil harga historis lewat
GetHistoricalMarketDataUseCase yang SUDAH ADA (reuse penuh, infra yang
sama dipakai CAPM/Fama-French/Research/ML historical), (2)
mengonversi bar historis menjadi `prices: list[float]` -- format yang
SUDAH diharapkan RunBacktestUseCase, lalu (3) memanggil
RunBacktestUseCase yang SUDAH ADA APA ADANYA -- SAMA PERSIS dengan
alur raw-array POST /backtest/run, hanya sumber harga-nya berbeda.

BEDA dari BacktestStrategyFromHistoricalDataUseCase (strategy-owned,
butuh strategy_id + ownership check, mendukung strategi ARBITRARY dari
Strategy Builder + benchmark + ML operands): use case ini generik,
TIDAK butuh strategy tersimpan/autentikasi, HANYA menjalankan strategi
Moving Average Crossover bawaan (persis /backtest/run) -- konsisten
dengan cakupan minimal yang diminta milestone ini.

Kegagalan resolusi historis (mis. Massive rate limit/auth/network,
symbol tidak valid, observasi kurang) TIDAK melempar exception --
dikembalikan sebagai status UNAVAILABLE + reason yang jelas, konsisten
dengan pola CAPM/Fama-French/Research/ML historical-data use case yang
sudah ada.
"""

from app.application.dto.backtest_dto import (
    RunBacktestFromHistoricalDataInput,
    RunBacktestFromHistoricalDataOutput,
    RunBacktestInput,
)
from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_backtest import RunBacktestUseCase
from app.domain.exceptions.domain_exceptions import DomainError, InvalidPriceSeriesError
from app.domain.value_objects.analysis_availability import AnalysisAvailability

# Sama dengan batas minimum yang sudah dipakai POST /backtest/run
# raw-array (lihat RunBacktestRequestSchema.prices, min_length=60).
_MIN_OBSERVATIONS = 60


class RunBacktestFromHistoricalDataUseCase:
    """Use case untuk menjalankan backtest Moving Average Crossover dari symbol + rentang tanggal."""

    def __init__(
        self,
        get_historical_market_data_use_case: GetHistoricalMarketDataUseCase,
        run_backtest_use_case: RunBacktestUseCase | None = None,
    ) -> None:
        self._get_historical_market_data_use_case = get_historical_market_data_use_case
        self._run_backtest_use_case = run_backtest_use_case or RunBacktestUseCase()

    async def execute(
        self, input_data: RunBacktestFromHistoricalDataInput
    ) -> RunBacktestFromHistoricalDataOutput:
        try:
            historical_result = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError as exc:
            return RunBacktestFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
            )

        bars = historical_result.bars
        if len(bars) < _MIN_OBSERVATIONS:
            return RunBacktestFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(bars)} historical observation(s) available for "
                    f"{input_data.symbol} in the requested range -- at least "
                    f"{_MIN_OBSERVATIONS} are required for this backtest."
                ),
                observations_used=len(bars),
            )

        prices = [float(b.close) for b in bars]

        try:
            result = self._run_backtest_use_case.execute(
                RunBacktestInput(
                    prices=prices,
                    short_window=input_data.short_window,
                    long_window=input_data.long_window,
                    initial_capital=input_data.initial_capital,
                    transaction_cost_pct=input_data.transaction_cost_pct,
                    slippage_pct=input_data.slippage_pct,
                    spread_cost_pct=input_data.spread_cost_pct,
                    fixed_fee=input_data.fixed_fee,
                    include_trades=input_data.include_trades,
                )
            )
        except InvalidPriceSeriesError as exc:
            return RunBacktestFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=len(bars),
            )

        return RunBacktestFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=len(bars),
        )
