"""
Presentation Layer: Quant Engine Router

Endpoint untuk kalkulasi kuantitatif (Black-Scholes, dan akan bertambah
dengan model lain di milestone berikutnya: Monte Carlo, VaR, dst).

Endpoint ini TIDAK memerlukan autentikasi -- kalkulasi murni fungsi
matematis stateless, tidak terikat data milik user tertentu.
"""

from fastapi import APIRouter, HTTPException, status

from app.application.dto.option_pricing_dto import PriceOptionInput
from app.application.use_cases.price_option import PriceOptionUseCase
from app.domain.exceptions.domain_exceptions import InvalidOptionParametersError
from app.presentation.schemas.option_pricing_schema import (
    PriceOptionRequestSchema,
    PriceOptionResponseSchema,
)

router = APIRouter(prefix="/quant", tags=["Quant Engine"])


@router.post("/options/price", response_model=PriceOptionResponseSchema)
def price_option(request: PriceOptionRequestSchema) -> PriceOptionResponseSchema:
    """Menghitung harga opsi Eropa (Black-Scholes) beserta Greeks-nya."""
    use_case = PriceOptionUseCase()
    try:
        result = use_case.execute(PriceOptionInput(**request.model_dump()))
    except InvalidOptionParametersError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return PriceOptionResponseSchema(**result.__dict__)
