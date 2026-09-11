"""
Presentation Layer: Economic Calendar Router

Endpoint ini TIDAK memerlukan autentikasi -- kalender ekonomi adalah
data makro publik yang sama untuk semua user, bukan data pribadi
(mengikuti pola yang sama dengan quant_router/risk_router: stateless,
tanpa ownership per-user).
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.application.dto.economic_calendar_dto import GetEconomicCalendarInput
from app.application.use_cases.get_economic_calendar import GetEconomicCalendarUseCase
from app.domain.entities.economic_event import EventImpact
from app.domain.exceptions.domain_exceptions import (
    EconomicCalendarProviderError,
    InvalidDateRangeError,
)
from app.presentation.dependencies.economic_calendar_dependencies import (
    get_economic_calendar_use_case,
)
from app.presentation.schemas.economic_calendar_schema import EconomicEventResponseSchema

router = APIRouter(prefix="/economic-calendar", tags=["Economic Calendar"])


@router.get("", response_model=list[EconomicEventResponseSchema])
async def get_economic_calendar(
    from_date: date = Query(..., alias="from", description="Tanggal awal (YYYY-MM-DD)"),
    to_date: date = Query(..., alias="to", description="Tanggal akhir (YYYY-MM-DD)"),
    country: str | None = Query(None, description="Filter kode negara, mis. 'US'"),
    currency: str | None = Query(None, description="Filter kode mata uang, mis. 'USD'"),
    impact: str | None = Query(
        None, pattern="^(LOW|MEDIUM|HIGH)$", description="Filter tingkat dampak"
    ),
    use_case: GetEconomicCalendarUseCase = Depends(get_economic_calendar_use_case),
) -> list[EconomicEventResponseSchema]:
    """Mengambil event kalender ekonomi dalam rentang tanggal & filter tertentu."""
    try:
        results = await use_case.execute(
            GetEconomicCalendarInput(
                from_date=from_date,
                to_date=to_date,
                country=country,
                currency=currency,
                impact=EventImpact(impact) if impact else None,
            )
        )
    except InvalidDateRangeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except EconomicCalendarProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return [EconomicEventResponseSchema(**r.__dict__) for r in results]
