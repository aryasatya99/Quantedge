"""
Presentation Layer: Fama-French Router
"""

from fastapi import APIRouter, Depends

from app.application.dto.fama_french_dto import (
    EstimateFamaFrenchFiveFactorFromHistoricalDataInput,
    EstimateFamaFrenchFiveFactorInput,
    EstimateFamaFrenchFromHistoricalDataInput,
    EstimateFamaFrenchInput,
)
from app.application.use_cases.estimate_fama_french import EstimateFamaFrenchUseCase
from app.application.use_cases.estimate_fama_french_five_factor import (
    EstimateFamaFrenchFiveFactorUseCase,
)
from app.application.use_cases.estimate_fama_french_five_factor_from_historical_data import (
    EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase,
)
from app.application.use_cases.estimate_fama_french_from_historical_data import (
    EstimateFamaFrenchFromHistoricalDataUseCase,
)
from app.presentation.dependencies.fama_french_dependencies import (
    get_estimate_fama_french_five_factor_from_historical_data_use_case,
    get_estimate_fama_french_from_historical_data_use_case,
)
from app.presentation.dependencies.rate_limit_dependencies import rate_limit_fama_french
from app.presentation.schemas.fama_french_schema import (
    EstimateFamaFrenchFiveFactorHistoricalRequestSchema,
    EstimateFamaFrenchFiveFactorHistoricalResponseSchema,
    EstimateFamaFrenchFiveFactorRequestSchema,
    EstimateFamaFrenchFiveFactorResponseSchema,
    EstimateFamaFrenchHistoricalRequestSchema,
    EstimateFamaFrenchHistoricalResponseSchema,
    EstimateFamaFrenchRequestSchema,
    EstimateFamaFrenchResponseSchema,
)

router = APIRouter(prefix="/fama-french", tags=["Fama-French"])


@router.post(
    "/estimate",
    response_model=EstimateFamaFrenchResponseSchema,
    dependencies=[Depends(rate_limit_fama_french)],
)
def estimate_fama_french(
    request: EstimateFamaFrenchRequestSchema,
) -> EstimateFamaFrenchResponseSchema:
    """Mengestimasi koefisien Fama-French 3-Factor Model via OLS regression."""
    use_case = EstimateFamaFrenchUseCase()
    result = use_case.execute(EstimateFamaFrenchInput(**request.model_dump()))
    return EstimateFamaFrenchResponseSchema(**result.__dict__)


@router.post(
    "/estimate/historical",
    response_model=EstimateFamaFrenchHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_fama_french)],
)
async def estimate_fama_french_from_historical_data(
    request: EstimateFamaFrenchHistoricalRequestSchema,
    use_case: EstimateFamaFrenchFromHistoricalDataUseCase = Depends(
        get_estimate_fama_french_from_historical_data_use_case
    ),
) -> EstimateFamaFrenchHistoricalResponseSchema:
    """
    Mengestimasi Fama-French dengan asset/market excess return
    diresolusi lewat Historical Market Data infra -- SMB/HML TETAP
    harus disuplai langsung (lihat
    EstimateFamaFrenchFromHistoricalDataUseCase), aplikasi ini tidak
    punya sumber data untuk itu. Publik (tanpa autentikasi), konsisten
    dengan POST /fama-french/estimate yang sudah ada.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    tidak bisa diresolusi -- TIDAK PERNAH mengarang koefisien
    Fama-French.
    """
    result = await use_case.execute(
        EstimateFamaFrenchFromHistoricalDataInput(
            asset_symbol=request.asset_symbol,
            market_symbol=request.market_symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            risk_free_rate=request.risk_free_rate,
            smb_returns=request.smb_returns,
            hml_returns=request.hml_returns,
        )
    )
    return EstimateFamaFrenchHistoricalResponseSchema(
        status=result.status,
        result=EstimateFamaFrenchResponseSchema(**result.result.__dict__)
        if result.result
        else None,
        reason=result.reason,
        observations_used=result.observations_used,
    )


@router.post(
    "/five-factor/estimate",
    response_model=EstimateFamaFrenchFiveFactorResponseSchema,
    dependencies=[Depends(rate_limit_fama_french)],
)
def estimate_fama_french_five_factor(
    request: EstimateFamaFrenchFiveFactorRequestSchema,
) -> EstimateFamaFrenchFiveFactorResponseSchema:
    """
    Mengestimasi koefisien Fama-French 5-Factor Model (MKT-RF, SMB,
    HML, RMW, CMA) via regresi OLS simultan (lihat
    FamaFrenchFiveFactorService -> FactorRegressionService, TIDAK ADA
    implementasi OLS kedua). Seluruh factor return HARUS disuplai
    caller -- aplikasi ini tidak punya sumber data RMW/CMA (atau
    SMB/HML) apa pun, TIDAK PERNAH dikarang.
    """
    use_case = EstimateFamaFrenchFiveFactorUseCase()
    result = use_case.execute(EstimateFamaFrenchFiveFactorInput(**request.model_dump()))
    return EstimateFamaFrenchFiveFactorResponseSchema(**result.__dict__)


@router.post(
    "/five-factor/estimate/historical",
    response_model=EstimateFamaFrenchFiveFactorHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_fama_french)],
)
async def estimate_fama_french_five_factor_from_historical_data(
    request: EstimateFamaFrenchFiveFactorHistoricalRequestSchema,
    use_case: EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase = Depends(
        get_estimate_fama_french_five_factor_from_historical_data_use_case
    ),
) -> EstimateFamaFrenchFiveFactorHistoricalResponseSchema:
    """
    Mengestimasi Fama-French 5-Factor dengan asset/market excess
    return diresolusi lewat Historical Market Data infra -- SMB/HML/
    RMW/CMA TETAP harus disuplai langsung (lihat
    EstimateFamaFrenchFiveFactorFromHistoricalDataUseCase), aplikasi
    ini tidak punya sumber data untuk itu. Publik (tanpa autentikasi),
    konsisten dengan POST /fama-french/estimate/historical yang sudah
    ada.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    tidak bisa diresolusi -- TIDAK PERNAH mengarang koefisien
    Fama-French.
    """
    result = await use_case.execute(
        EstimateFamaFrenchFiveFactorFromHistoricalDataInput(
            asset_symbol=request.asset_symbol,
            market_symbol=request.market_symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            risk_free_rate=request.risk_free_rate,
            smb_returns=request.smb_returns,
            hml_returns=request.hml_returns,
            rmw_returns=request.rmw_returns,
            cma_returns=request.cma_returns,
        )
    )
    return EstimateFamaFrenchFiveFactorHistoricalResponseSchema(
        status=result.status,
        result=EstimateFamaFrenchFiveFactorResponseSchema(**result.result.__dict__)
        if result.result
        else None,
        reason=result.reason,
        observations_used=result.observations_used,
    )
