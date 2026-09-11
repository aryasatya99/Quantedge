"""
Presentation Layer: Watchlist Router

Semua endpoint WAJIB autentikasi, karena watchlist adalah data pribadi
milik masing-masing user.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.dto.watchlist_dto import AddWatchlistItemInput
from app.application.use_cases.add_watchlist_item import AddWatchlistItemUseCase
from app.application.use_cases.delete_watchlist_item import DeleteWatchlistItemUseCase
from app.application.use_cases.get_watchlist import GetWatchlistUseCase
from app.domain.exceptions.domain_exceptions import (
    InvalidSymbolError,
    UnauthorizedHoldingAccessError,
    WatchlistItemAlreadyExistsError,
    WatchlistItemNotFoundError,
)
from app.presentation.dependencies.current_user_dependency import get_current_user_id
from app.presentation.dependencies.watchlist_dependencies import (
    get_add_watchlist_item_use_case,
    get_delete_watchlist_item_use_case,
    get_watchlist_use_case,
)
from app.presentation.schemas.watchlist_schema import (
    AddWatchlistItemRequestSchema,
    MessageResponseSchema,
    WatchlistItemResponseSchema,
)

router = APIRouter(prefix="/watchlist", tags=["Watchlist"])


@router.post("/items", response_model=WatchlistItemResponseSchema, status_code=status.HTTP_201_CREATED)
async def add_watchlist_item(
    request: AddWatchlistItemRequestSchema,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: AddWatchlistItemUseCase = Depends(get_add_watchlist_item_use_case),
) -> WatchlistItemResponseSchema:
    """Menambah symbol ke watchlist user."""
    try:
        result = await use_case.execute(AddWatchlistItemInput(user_id=user_id, symbol=request.symbol))
    except WatchlistItemAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except InvalidSymbolError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return WatchlistItemResponseSchema(**result.__dict__)


@router.get("/items", response_model=list[WatchlistItemResponseSchema])
async def get_watchlist(
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: GetWatchlistUseCase = Depends(get_watchlist_use_case),
) -> list[WatchlistItemResponseSchema]:
    """Mengambil seluruh watchlist milik user yang sedang login."""
    results = await use_case.execute(user_id)
    return [WatchlistItemResponseSchema(**r.__dict__) for r in results]


@router.delete("/items/{item_id}", response_model=MessageResponseSchema)
async def delete_watchlist_item(
    item_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: DeleteWatchlistItemUseCase = Depends(get_delete_watchlist_item_use_case),
) -> MessageResponseSchema:
    """Menghapus item dari watchlist."""
    try:
        await use_case.execute(item_id, user_id)
    except WatchlistItemNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedHoldingAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    return MessageResponseSchema(message="Item berhasil dihapus dari watchlist")
