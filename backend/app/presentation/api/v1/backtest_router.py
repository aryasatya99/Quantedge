"""
Presentation Layer: Backtest Router
"""

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.dto.backtest_dto import RunBacktestFromHistoricalDataInput, RunBacktestInput
from app.application.use_cases.run_backtest import RunBacktestUseCase
from app.application.use_cases.run_backtest_from_historical_data import (
    RunBacktestFromHistoricalDataUseCase,
)
from app.presentation.dependencies.backtest_dependencies import (
    get_run_backtest_from_historical_data_use_case,
)
from app.presentation.dependencies.rate_limit_dependencies import rate_limit_backtest
from app.presentation.schemas.backtest_schema import (
    RunBacktestHistoricalRequestSchema,
    RunBacktestHistoricalResponseSchema,
    RunBacktestRequestSchema,
    RunBacktestResponseSchema,
)

router = APIRouter(prefix="/backtest", tags=["Backtesting"])


@router.post("/run", response_model=RunBacktestResponseSchema, dependencies=[Depends(rate_limit_backtest)])
def run_backtest(request: RunBacktestRequestSchema) -> RunBacktestResponseSchema:
    """Menjalankan backtest strategi Moving Average Crossover terhadap data harga historis."""
    if request.short_window >= request.long_window:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="short_window harus lebih kecil dari long_window",
        )

    use_case = RunBacktestUseCase()
    result = use_case.execute(RunBacktestInput(
        prices=request.prices,
        short_window=request.short_window,
        long_window=request.long_window,
        initial_capital=request.initial_capital,
        transaction_cost_pct=request.transaction_cost_pct,
        benchmark_prices=request.benchmark_prices,
        risk_free_rate=request.risk_free_rate,
        slippage_pct=request.slippage_pct,
        spread_cost_pct=request.spread_cost_pct,
        fixed_fee=request.fixed_fee,
        include_trades=request.include_trades,
    ))
    return RunBacktestResponseSchema(**result.__dict__)


@router.post(
    "/run/historical",
    response_model=RunBacktestHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_backtest)],
)
async def run_backtest_from_historical_data(
    request: RunBacktestHistoricalRequestSchema,
    use_case: RunBacktestFromHistoricalDataUseCase = Depends(
        get_run_backtest_from_historical_data_use_case
    ),
) -> RunBacktestHistoricalResponseSchema:
    """
    Menjalankan backtest strategi Moving Average Crossover bawaan dari
    symbol + rentang tanggal (bukan array harga mentah) -- meresolusi
    harga historis lewat Historical Market Data infra yang sudah ada
    (SAMA PERSIS dipakai CAPM/Fama-French/Research/ML historical),
    lalu menjalankan BacktestingService yang SAMA PERSIS dengan POST
    /backtest/run. Publik (tanpa autentikasi), konsisten dengan
    endpoint raw-array yang sudah ada -- BEDA dari
    POST /strategies/{id}/backtest/historical yang strategy-owned dan
    butuh autentikasi.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi (mis. Massive rate limit/auth/network)
    atau observasi historis tidak cukup.
    """
    if request.short_window >= request.long_window:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="short_window harus lebih kecil dari long_window",
        )

    output = await use_case.execute(
        RunBacktestFromHistoricalDataInput(
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            short_window=request.short_window,
            long_window=request.long_window,
            initial_capital=request.initial_capital,
            transaction_cost_pct=request.transaction_cost_pct,
            slippage_pct=request.slippage_pct,
            spread_cost_pct=request.spread_cost_pct,
            fixed_fee=request.fixed_fee,
            include_trades=request.include_trades,
        )
    )
    return RunBacktestHistoricalResponseSchema(
        status=output.status,
        result=RunBacktestResponseSchema(**output.result.__dict__) if output.result else None,
        reason=output.reason,
        observations_used=output.observations_used,
    )
