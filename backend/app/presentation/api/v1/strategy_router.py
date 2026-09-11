"""
Presentation Layer: Strategy Router (Visual Strategy Builder)

Semua endpoint WAJIB autentikasi (lewat get_current_user_id) dan
menegakkan ownership persis pola yang sama dengan Portfolio/Watchlist/
Reports (P1-4): strategy hanya bisa dibaca/diubah/dihapus/di-backtest
oleh pemiliknya. 404 untuk strategy yang tidak ada, 403 untuk strategy
milik user lain (bukan 404, konsisten dengan pola existing di
portfolio_router.py/watchlist_router.py).

POST /strategies/{id}/backtest TIDAK menjalankan engine baru -- lihat
BacktestStrategyUseCase, yang memanggil BacktestingService yang sudah
ada persis sama seperti /backtest/run.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.dto.backtest_dto import RunBacktestOutput
from app.application.dto.strategy_dto import (
    BacktestStrategyFromHistoricalDataInput,
    BacktestStrategyInput,
    SaveStrategyInput,
)
from app.application.use_cases.backtest_strategy import BacktestStrategyUseCase
from app.application.use_cases.backtest_strategy_from_historical_data import (
    BacktestStrategyFromHistoricalDataUseCase,
)
from app.application.use_cases.create_strategy import CreateStrategyUseCase
from app.application.use_cases.delete_strategy import DeleteStrategyUseCase
from app.application.use_cases.get_strategy import GetStrategyUseCase, ListStrategiesUseCase
from app.application.use_cases.update_strategy import UpdateStrategyInput, UpdateStrategyUseCase
from app.domain.exceptions.domain_exceptions import (
    StrategyNotFoundError,
    StrategyValidationError,
    UnauthorizedStrategyAccessError,
)
from app.presentation.api.v1.strategy_mapper import (
    group_domain_to_dict,
    group_schema_to_domain,
    position_sizing_domain_to_dict,
    position_sizing_schema_to_domain,
)
from app.presentation.dependencies.current_user_dependency import get_current_user_id
from app.presentation.dependencies.strategy_dependencies import (
    get_backtest_strategy_from_historical_data_use_case,
    get_backtest_strategy_use_case,
    get_create_strategy_use_case,
    get_delete_strategy_use_case,
    get_get_strategy_use_case,
    get_list_strategies_use_case,
    get_update_strategy_use_case,
)
from app.presentation.schemas.backtest_schema import RunBacktestResponseSchema
from app.presentation.schemas.strategy_schema import (
    BacktestStrategyHistoricalRequestSchema,
    BacktestStrategyHistoricalResponseSchema,
    BacktestStrategyRequestSchema,
    CreateStrategyRequestSchema,
    MessageResponseSchema,
    StrategyResponseSchema,
    UpdateStrategyRequestSchema,
)

router = APIRouter(prefix="/strategies", tags=["Strategy Builder"])


def _to_response(result) -> StrategyResponseSchema:
    return StrategyResponseSchema(
        id=str(result.id),
        name=result.name,
        description=result.description,
        symbol=result.symbol,
        timeframe=result.timeframe,
        entry_rule=group_domain_to_dict(result.entry_rule),
        exit_rule=group_domain_to_dict(result.exit_rule),
        position_sizing=position_sizing_domain_to_dict(result.position_sizing),
        condition_count=result.condition_count,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


@router.post("", response_model=StrategyResponseSchema, status_code=status.HTTP_201_CREATED)
async def create_strategy(
    request: CreateStrategyRequestSchema,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: CreateStrategyUseCase = Depends(get_create_strategy_use_case),
) -> StrategyResponseSchema:
    """Membuat strategy baru milik user yang sedang login."""
    try:
        result = await use_case.execute(
            SaveStrategyInput(
                user_id=user_id,
                name=request.name,
                description=request.description,
                symbol=request.symbol,
                timeframe=request.timeframe,
                entry_rule=group_schema_to_domain(request.entry_rule),
                exit_rule=group_schema_to_domain(request.exit_rule),
                position_sizing=position_sizing_schema_to_domain(request.position_sizing),
            )
        )
    except StrategyValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return _to_response(result)


@router.get("", response_model=list[StrategyResponseSchema])
async def list_strategies(
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: ListStrategiesUseCase = Depends(get_list_strategies_use_case),
) -> list[StrategyResponseSchema]:
    """Mengambil seluruh strategy milik user yang sedang login."""
    results = await use_case.execute(user_id)
    return [_to_response(r) for r in results]


@router.get("/{strategy_id}", response_model=StrategyResponseSchema)
async def get_strategy(
    strategy_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: GetStrategyUseCase = Depends(get_get_strategy_use_case),
) -> StrategyResponseSchema:
    """Mengambil satu strategy milik user yang sedang login."""
    try:
        result = await use_case.execute(strategy_id, user_id)
    except StrategyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedStrategyAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    return _to_response(result)


@router.put("/{strategy_id}", response_model=StrategyResponseSchema)
async def update_strategy(
    strategy_id: uuid.UUID,
    request: UpdateStrategyRequestSchema,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: UpdateStrategyUseCase = Depends(get_update_strategy_use_case),
) -> StrategyResponseSchema:
    """Memperbarui strategy yang sudah ada."""
    try:
        result = await use_case.execute(
            UpdateStrategyInput(
                strategy_id=strategy_id,
                user_id=user_id,
                name=request.name,
                description=request.description,
                symbol=request.symbol,
                timeframe=request.timeframe,
                entry_rule=group_schema_to_domain(request.entry_rule),
                exit_rule=group_schema_to_domain(request.exit_rule),
                position_sizing=position_sizing_schema_to_domain(request.position_sizing),
            )
        )
    except StrategyValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except StrategyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedStrategyAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    return _to_response(result)


@router.delete("/{strategy_id}", response_model=MessageResponseSchema)
async def delete_strategy(
    strategy_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: DeleteStrategyUseCase = Depends(get_delete_strategy_use_case),
) -> MessageResponseSchema:
    """Menghapus strategy."""
    try:
        await use_case.execute(strategy_id, user_id)
    except StrategyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedStrategyAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    return MessageResponseSchema(message="Strategy berhasil dihapus")


@router.post("/{strategy_id}/backtest", response_model=RunBacktestResponseSchema)
async def backtest_strategy(
    strategy_id: uuid.UUID,
    request: BacktestStrategyRequestSchema,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: BacktestStrategyUseCase = Depends(get_backtest_strategy_use_case),
) -> RunBacktestResponseSchema:
    """
    Menjalankan backtest sebuah strategy lewat Backtesting Engine yang
    sudah ada (lihat BacktestStrategyUseCase) -- response memakai
    schema yang SAMA dengan POST /backtest/run, tidak ada format baru.
    """
    try:
        result: RunBacktestOutput = await use_case.execute(
            BacktestStrategyInput(
                strategy_id=strategy_id,
                user_id=user_id,
                prices=request.prices,
                initial_capital=request.initial_capital,
                transaction_cost_pct=request.transaction_cost_pct,
                benchmark_prices=request.benchmark_prices,
                risk_free_rate=request.risk_free_rate,
                slippage_pct=request.slippage_pct,
                spread_cost_pct=request.spread_cost_pct,
                fixed_fee=request.fixed_fee,
                include_trades=request.include_trades,
            )
        )
    except StrategyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedStrategyAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    return RunBacktestResponseSchema(**result.__dict__)


@router.post(
    "/{strategy_id}/backtest/historical", response_model=BacktestStrategyHistoricalResponseSchema
)
async def backtest_strategy_from_historical_data(
    strategy_id: uuid.UUID,
    request: BacktestStrategyHistoricalRequestSchema,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: BacktestStrategyFromHistoricalDataUseCase = Depends(
        get_backtest_strategy_from_historical_data_use_case
    ),
) -> BacktestStrategyHistoricalResponseSchema:
    """
    Menjalankan backtest sebuah strategy langsung dari symbol + rentang
    tanggal -- Historical Market Data infra mengambil harganya, lalu
    diserahkan ke BacktestingService yang SUDAH ADA (persis
    BacktestStrategyUseCase, hanya sumber harganya berbeda). Ownership
    strategy WAJIB diverifikasi (404/403) sebelum data historis apa
    pun diambil.

    Mengembalikan HTTP 200 dengan status UNAVAILABLE (bukan error 5xx)
    kalau data historis belum bisa diresolusi (mis. belum ada vendor
    riil terpasang) atau observasi historis tidak cukup untuk strategi
    ini.
    """
    try:
        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy_id,
                user_id=user_id,
                symbol=request.symbol,
                start_date=request.start_date,
                end_date=request.end_date,
                initial_capital=request.initial_capital,
                transaction_cost_pct=request.transaction_cost_pct,
                benchmark_symbol=request.benchmark_symbol,
                risk_free_rate=request.risk_free_rate,
                slippage_pct=request.slippage_pct,
                spread_cost_pct=request.spread_cost_pct,
                fixed_fee=request.fixed_fee,
                include_trades=request.include_trades,
            )
        )
    except StrategyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedStrategyAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    return BacktestStrategyHistoricalResponseSchema(
        status=result.status,
        result=RunBacktestResponseSchema(**result.result.__dict__) if result.result else None,
        reason=result.reason,
        observations_used=result.observations_used,
    )
