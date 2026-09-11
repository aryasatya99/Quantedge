"""
Presentation Layer: Generic Factor Model Router

GET /factors/available: statis, tanpa autentikasi (persis pola
Risk Analytics/CAPM/Fama-French -- stateless, tidak ada data pribadi).

POST /factors/analyze: WAJIB autentikasi (lewat get_current_user_id),
selalu menganalisis portfolio user yang sedang login -- TIDAK menerima
ID portfolio apa pun di path/body, persis pola yang sama dengan
Reports dan Strategy Builder (P1-4). Ini menghilangkan permukaan
serangan IDOR sama sekali.

Tidak ada GET /factors/report -- aplikasi ini tidak menyimpan/
mem-persist hasil laporan apa pun (Reports & Factor Model selalu
dihitung ulang on-demand dari data saat ini), jadi "laporan terakhir"
bukan kapabilitas yang benar-benar ada. Menambah endpoint itu berarti
membangun persistence baru yang tidak diminta secara eksplisit --
didokumentasikan sebagai keterbatasan, bukan diimplementasikan sebagai
placeholder kosong.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.dto.factor_model_dto import AnalyzeFactorModelInput
from app.application.use_cases.analyze_factor_model import AnalyzeFactorModelUseCase
from app.application.use_cases.list_available_factors import ListAvailableFactorsUseCase
from app.domain.exceptions.domain_exceptions import FactorValidationError
from app.presentation.dependencies.factor_model_dependencies import (
    get_analyze_factor_model_use_case,
    get_list_available_factors_use_case,
)
from app.presentation.dependencies.rate_limit_dependencies import rate_limit_factor_model
from app.presentation.schemas.factor_model_schema import (
    AnalyzeFactorModelRequestSchema,
    FactorDefinitionResponseSchema,
    FactorModelResultResponseSchema,
)

router = APIRouter(prefix="/factors", tags=["Factor Model"])


@router.get("/available", response_model=list[FactorDefinitionResponseSchema])
def list_available_factors(
    use_case: ListAvailableFactorsUseCase = Depends(get_list_available_factors_use_case),
) -> list[FactorDefinitionResponseSchema]:
    """Mengambil whitelist factor generik yang didukung (Market/Size/Value/Momentum/Quality/Low Volatility)."""
    results = use_case.execute()
    return [FactorDefinitionResponseSchema(**r.__dict__) for r in results]


@router.post("/analyze", response_model=FactorModelResultResponseSchema)
async def analyze_factor_model(
    request: AnalyzeFactorModelRequestSchema,
    user_id: uuid.UUID = Depends(rate_limit_factor_model),
    use_case: AnalyzeFactorModelUseCase = Depends(get_analyze_factor_model_use_case),
) -> FactorModelResultResponseSchema:
    """
    Menjalankan Generic Factor Model terhadap portfolio milik user yang
    sedang login. Rate-limited per user_id lewat rate_limit_factor_model
    (menggantikan Depends(get_current_user_id) langsung, pola yang sama
    dengan rate_limit_change_password).
    """
    try:
        result = await use_case.execute(
            AnalyzeFactorModelInput(
                user_id=user_id,
                factor_ids=request.factor_ids,
                asset_returns=request.asset_returns,
                factor_returns=request.factor_returns,
                asset_symbol=request.asset_symbol,
                start_date=request.start_date,
                end_date=request.end_date,
                benchmark_symbols=request.benchmark_symbols,
            )
        )
    except FactorValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return FactorModelResultResponseSchema(
        portfolio_value=result.portfolio_value,
        factors=[f.__dict__ for f in result.factors],
        total_factor_contribution=result.total_factor_contribution,
        explanation=result.explanation,
        generated_at=result.generated_at,
    )
