"""
Presentation Layer: Risk Analytics Router

Endpoint untuk VaR, Monte Carlo Simulation, dan Stress Testing.
Semua stateless -- tidak memerlukan autentikasi maupun database.

Endpoint /historical (VaR, Monte Carlo) TETAP stateless/tanpa
autentikasi (konsisten dengan raw-array), tapi butuh DB session lewat
GetReturnSeriesUseCase/GetHistoricalMarketDataUseCase (Historical
Market Data infra) -- lihat risk_analytics_dependencies.py.
"""

from fastapi import APIRouter, Depends, Query

from app.application.dto.risk_analytics_dto import (
    CalculateVarFromHistoricalDataInput,
    CalculateVarInput,
    RunMonteCarloFromHistoricalDataInput,
    RunMonteCarloInput,
    RunStressTestFromHistoricalDataInput,
)
from app.application.use_cases.calculate_var import CalculateVarUseCase
from app.application.use_cases.calculate_var_from_historical_data import (
    CalculateVarFromHistoricalDataUseCase,
)
from app.application.use_cases.run_monte_carlo import RunMonteCarloUseCase
from app.application.use_cases.run_monte_carlo_from_historical_data import (
    RunMonteCarloFromHistoricalDataUseCase,
)
from app.application.use_cases.run_stress_test import RunStressTestUseCase
from app.application.use_cases.run_stress_test_from_historical_data import (
    RunStressTestFromHistoricalDataUseCase,
)
from app.presentation.dependencies.rate_limit_dependencies import rate_limit_risk_analytics
from app.presentation.dependencies.risk_analytics_dependencies import (
    get_calculate_var_from_historical_data_use_case,
    get_run_monte_carlo_from_historical_data_use_case,
    get_run_stress_test_from_historical_data_use_case,
)
from app.presentation.schemas.risk_analytics_schema import (
    CalculateVarHistoricalRequestSchema,
    CalculateVarHistoricalResponseSchema,
    CalculateVarRequestSchema,
    CalculateVarResponseSchema,
    RunMonteCarloHistoricalRequestSchema,
    RunMonteCarloHistoricalResponseSchema,
    RunMonteCarloRequestSchema,
    RunMonteCarloResponseSchema,
    RunStressTestHistoricalRequestSchema,
    RunStressTestHistoricalResponseSchema,
    StressTestResponseSchema,
)

router = APIRouter(prefix="/risk", tags=["Risk Analytics"])


@router.post("/var", response_model=CalculateVarResponseSchema)
def calculate_var(request: CalculateVarRequestSchema) -> CalculateVarResponseSchema:
    """Menghitung Historical VaR, Parametric VaR, dan Conditional VaR (CVaR)."""
    use_case = CalculateVarUseCase()
    result = use_case.execute(CalculateVarInput(
        returns=request.returns,
        confidence_level=request.confidence_level,
    ))
    return CalculateVarResponseSchema(**result.__dict__)


@router.post(
    "/var/historical",
    response_model=CalculateVarHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_risk_analytics)],
)
async def calculate_var_from_historical_data(
    request: CalculateVarHistoricalRequestSchema,
    use_case: CalculateVarFromHistoricalDataUseCase = Depends(
        get_calculate_var_from_historical_data_use_case
    ),
) -> CalculateVarHistoricalResponseSchema:
    """
    Menghitung VaR dari symbol + rentang tanggal (bukan array return
    mentah) -- meresolusi return series lewat Historical Market Data
    infra, lalu menjalankan RiskAnalyticsService yang sama persis dengan
    POST /risk/var. Publik (tanpa autentikasi), konsisten dengan
    endpoint VaR yang sudah ada -- data historis harga bukan data
    pribadi milik user mana pun.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi (mis. Massive rate limit/auth/network)
    atau observasi tidak cukup.
    """
    result = await use_case.execute(
        CalculateVarFromHistoricalDataInput(
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            confidence_level=request.confidence_level,
        )
    )
    return CalculateVarHistoricalResponseSchema(
        status=result.status,
        result=CalculateVarResponseSchema(**result.result.__dict__) if result.result else None,
        reason=result.reason,
        observations_used=result.observations_used,
    )


@router.post("/monte-carlo", response_model=RunMonteCarloResponseSchema)
def run_monte_carlo(request: RunMonteCarloRequestSchema) -> RunMonteCarloResponseSchema:
    """Menjalankan simulasi Monte Carlo (Geometric Brownian Motion)."""
    use_case = RunMonteCarloUseCase()
    result = use_case.execute(RunMonteCarloInput(
        initial_price=request.initial_price,
        expected_return=request.expected_return,
        volatility=request.volatility,
        time_horizon_years=request.time_horizon_years,
        num_simulations=request.num_simulations,
    ))
    return RunMonteCarloResponseSchema(**result.__dict__)


@router.post(
    "/monte-carlo/historical",
    response_model=RunMonteCarloHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_risk_analytics)],
)
async def run_monte_carlo_from_historical_data(
    request: RunMonteCarloHistoricalRequestSchema,
    use_case: RunMonteCarloFromHistoricalDataUseCase = Depends(
        get_run_monte_carlo_from_historical_data_use_case
    ),
) -> RunMonteCarloHistoricalResponseSchema:
    """
    Menjalankan simulasi Monte Carlo GBM dari symbol + rentang tanggal --
    initial_price/expected_return/volatility diturunkan dari data
    historis riil (lewat Historical Market Data infra) alih-alih
    disuplai manual, lalu diserahkan ke MonteCarloService yang sama
    persis dengan POST /risk/monte-carlo. Publik (tanpa autentikasi).

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi atau observasi tidak cukup.
    """
    result = await use_case.execute(
        RunMonteCarloFromHistoricalDataInput(
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            time_horizon_years=request.time_horizon_years,
            num_simulations=request.num_simulations,
        )
    )
    return RunMonteCarloHistoricalResponseSchema(
        status=result.status,
        result=RunMonteCarloResponseSchema(**result.result.__dict__) if result.result else None,
        reason=result.reason,
        observations_used=result.observations_used,
        initial_price=result.initial_price,
        expected_return=result.expected_return,
        volatility=result.volatility,
    )


@router.get("/stress-test", response_model=list[StressTestResponseSchema])
def run_stress_test(
    portfolio_value: float = Query(..., gt=0, description="Nilai total portfolio saat ini"),
) -> list[StressTestResponseSchema]:
    """Menjalankan seluruh skenario stress test historis terhadap nilai portfolio."""
    use_case = RunStressTestUseCase()
    results = use_case.execute(portfolio_value)
    return [StressTestResponseSchema(**r.__dict__) for r in results]


@router.post(
    "/stress-test/historical",
    response_model=RunStressTestHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_risk_analytics)],
)
async def run_stress_test_from_historical_data(
    request: RunStressTestHistoricalRequestSchema,
    use_case: RunStressTestFromHistoricalDataUseCase = Depends(
        get_run_stress_test_from_historical_data_use_case
    ),
) -> RunStressTestHistoricalResponseSchema:
    """
    SAMA PERSIS GET /risk/stress-test, kecuali `portfolio_value`
    diganti `symbol`/`start_date`/`end_date`/`shares` -- portfolio_value
    diturunkan dari harga penutupan RIIL PALING BARU (`shares *
    last_close`, diresolusi lewat Historical Market Data infra yang
    sudah ada) alih-alih diketik manual. Skenario shock historis
    (2008/COVID/dot-com/flash crash) itu sendiri TIDAK berubah -- lihat
    RunStressTestFromHistoricalDataUseCase. Publik (tanpa autentikasi),
    konsisten dengan endpoint raw-array yang sudah ada.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi (mis. Massive rate limit/auth/network)
    atau tidak ada observasi sama sekali.
    """
    output = await use_case.execute(
        RunStressTestFromHistoricalDataInput(
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            shares=request.shares,
        )
    )
    return RunStressTestHistoricalResponseSchema(
        status=output.status,
        result=[StressTestResponseSchema(**r.__dict__) for r in output.result]
        if output.result is not None
        else None,
        reason=output.reason,
        observations_used=output.observations_used,
        last_close=output.last_close,
        portfolio_value=output.portfolio_value,
    )
