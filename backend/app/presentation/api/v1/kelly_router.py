"""
Presentation Layer: Kelly Criterion Router
"""

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.dto.kelly_dto import CalculateKellyFromHistoricalDataInput, CalculateKellyInput
from app.application.use_cases.calculate_kelly import CalculateKellyUseCase
from app.application.use_cases.calculate_kelly_from_historical_data import (
    CalculateKellyFromHistoricalDataUseCase,
)
from app.presentation.dependencies.kelly_dependencies import (
    get_calculate_kelly_from_historical_data_use_case,
)
from app.presentation.dependencies.rate_limit_dependencies import rate_limit_kelly
from app.presentation.schemas.kelly_schema import (
    CalculateKellyHistoricalRequestSchema,
    CalculateKellyHistoricalResponseSchema,
    CalculateKellyRequestSchema,
    CalculateKellyResponseSchema,
)

router = APIRouter(prefix="/kelly", tags=["Kelly Criterion"])


@router.post("/calculate", response_model=CalculateKellyResponseSchema)
def calculate_kelly(request: CalculateKellyRequestSchema) -> CalculateKellyResponseSchema:
    """Menghitung Kelly Criterion (mode binary atau continuous)."""
    use_case = CalculateKellyUseCase()
    try:
        result = use_case.execute(CalculateKellyInput(**request.model_dump()))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return CalculateKellyResponseSchema(**result.__dict__)


@router.post(
    "/historical",
    response_model=CalculateKellyHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_kelly)],
)
async def calculate_kelly_from_historical_data(
    request: CalculateKellyHistoricalRequestSchema,
    use_case: CalculateKellyFromHistoricalDataUseCase = Depends(
        get_calculate_kelly_from_historical_data_use_case
    ),
) -> CalculateKellyHistoricalResponseSchema:
    """
    Menghitung Kelly Criterion (HANYA mode continuous, lihat
    CalculateKellyFromHistoricalDataUseCase) dari symbol + rentang
    tanggal -- expected_return/variance diturunkan dari data historis
    riil lewat Historical Market Data infra, lalu diserahkan ke
    KellyCriterionService.continuous_kelly yang sama persis dengan
    POST /kelly/calculate mode continuous. Publik (tanpa autentikasi).

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi, observasi tidak cukup, atau variance
    historis <= 0.
    """
    result = await use_case.execute(
        CalculateKellyFromHistoricalDataInput(
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
        )
    )
    return CalculateKellyHistoricalResponseSchema(
        status=result.status,
        result=CalculateKellyResponseSchema(**result.result.__dict__) if result.result else None,
        reason=result.reason,
        observations_used=result.observations_used,
        expected_return=result.expected_return,
        variance=result.variance,
    )
