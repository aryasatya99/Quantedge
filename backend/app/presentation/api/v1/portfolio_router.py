"""
Presentation Layer: Portfolio Router

Semua endpoint di sini WAJIB autentikasi (lewat get_current_user_id),
karena portfolio adalah data pribadi milik masing-masing user.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.dto.portfolio_dto import AddHoldingInput, UpdateHoldingInput
from app.application.use_cases.add_holding import AddHoldingUseCase
from app.application.use_cases.delete_holding import DeleteHoldingUseCase
from app.application.use_cases.get_portfolio import GetPortfolioUseCase
from app.application.use_cases.update_holding import UpdateHoldingUseCase
from app.domain.exceptions.domain_exceptions import (
    HoldingNotFoundError,
    InvalidQuantityError,
    InvalidSymbolError,
    UnauthorizedHoldingAccessError,
)
from app.presentation.dependencies.current_user_dependency import get_current_user_id
from app.presentation.dependencies.portfolio_dependencies import (
    get_add_holding_use_case,
    get_delete_holding_use_case,
    get_portfolio_use_case,
    get_update_holding_use_case,
)
from app.presentation.schemas.portfolio_schema import (
    AddHoldingRequestSchema,
    HoldingResponseSchema,
    MessageResponseSchema,
    UpdateHoldingRequestSchema,
)

router = APIRouter(prefix="/portfolio", tags=["Portfolio"])


@router.post("/holdings", response_model=HoldingResponseSchema, status_code=status.HTTP_201_CREATED)
async def add_holding(
    request: AddHoldingRequestSchema,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: AddHoldingUseCase = Depends(get_add_holding_use_case),
) -> HoldingResponseSchema:
    """Menambah holding baru (atau average-in ke holding yang sudah ada)."""
    try:
        result = await use_case.execute(AddHoldingInput(
            user_id=user_id,
            symbol=request.symbol,
            quantity=request.quantity,
            average_buy_price=request.average_buy_price,
        ))
    except (InvalidQuantityError, InvalidSymbolError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return HoldingResponseSchema(**result.__dict__)


@router.get("/holdings", response_model=list[HoldingResponseSchema])
async def get_holdings(
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: GetPortfolioUseCase = Depends(get_portfolio_use_case),
) -> list[HoldingResponseSchema]:
    """Mengambil seluruh holding (portfolio) milik user yang sedang login."""
    results = await use_case.execute(user_id)
    return [HoldingResponseSchema(**r.__dict__) for r in results]


@router.put("/holdings/{holding_id}", response_model=HoldingResponseSchema)
async def update_holding(
    holding_id: uuid.UUID,
    request: UpdateHoldingRequestSchema,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: UpdateHoldingUseCase = Depends(get_update_holding_use_case),
) -> HoldingResponseSchema:
    """Memperbarui holding yang sudah ada."""
    try:
        result = await use_case.execute(UpdateHoldingInput(
            holding_id=holding_id,
            user_id=user_id,
            quantity=request.quantity,
            average_buy_price=request.average_buy_price,
        ))
    except InvalidQuantityError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except HoldingNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedHoldingAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    return HoldingResponseSchema(**result.__dict__)


@router.delete("/holdings/{holding_id}", response_model=MessageResponseSchema)
async def delete_holding(
    holding_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: DeleteHoldingUseCase = Depends(get_delete_holding_use_case),
) -> MessageResponseSchema:
    """Menghapus holding."""
    try:
        await use_case.execute(holding_id, user_id)
    except HoldingNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedHoldingAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    return MessageResponseSchema(message="Holding berhasil dihapus")
