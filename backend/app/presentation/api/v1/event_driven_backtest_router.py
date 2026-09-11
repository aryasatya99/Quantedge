"""
Presentation Layer: Event-Driven Backtest Router

POST /api/v1/backtests -- discrete, next-bar-open backtest engine
(distinct from POST /backtest/run(/historical), which is the existing
return-based Moving Average Crossover engine). Public, rate-limited,
same convention as the other historical-data-backed backtest endpoint.
"""

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.dto.event_driven_backtest_dto import RunEventDrivenBacktestInput
from app.application.use_cases.run_event_driven_backtest import (
    InvalidBacktestRequestError,
    RunEventDrivenBacktestUseCase,
)
from app.presentation.dependencies.event_driven_backtest_dependencies import (
    get_run_event_driven_backtest_use_case,
)
from app.presentation.dependencies.rate_limit_dependencies import rate_limit_backtest
from app.presentation.schemas.event_driven_backtest_schema import (
    OrderResponseSchema,
    RunEventDrivenBacktestEnvelopeSchema,
    RunEventDrivenBacktestRequestSchema,
    RunEventDrivenBacktestResponseSchema,
    SnapshotResponseSchema,
    SummaryResponseSchema,
    TradeResponseSchema,
)

router = APIRouter(prefix="/backtests", tags=["Backtesting (Event-Driven)"])


@router.post(
    "",
    response_model=RunEventDrivenBacktestEnvelopeSchema,
    dependencies=[Depends(rate_limit_backtest)],
)
async def run_event_driven_backtest(
    request: RunEventDrivenBacktestRequestSchema,
    use_case: RunEventDrivenBacktestUseCase = Depends(get_run_event_driven_backtest_use_case),
) -> RunEventDrivenBacktestEnvelopeSchema:
    """
    Runs a deterministic, discrete event-driven backtest: signals from
    candle N execute at candle N+1's open (see EventDrivenBacktestEngine
    for the full execution model / look-ahead-bias prevention).
    """
    try:
        output = await use_case.execute(
            RunEventDrivenBacktestInput(
                symbol=request.symbol,
                timeframe=request.timeframe,
                start_date=request.start_date,
                end_date=request.end_date,
                initial_capital=_to_decimal(request.initial_capital),
                strategy=request.strategy,
                strategy_parameters=request.strategy_parameters,
                commission=_to_decimal(request.commission),
                slippage=_to_decimal(request.slippage),
                position_sizing_method=request.position_sizing_method,
                position_size=_to_decimal(request.position_size),
                benchmark=request.benchmark,
            )
        )
    except (InvalidBacktestRequestError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return RunEventDrivenBacktestEnvelopeSchema(
        status=output.status.value,
        result=_to_response_schema(output.result) if output.result is not None else None,
        reason=output.reason,
        observations_used=output.observations_used,
    )


def _to_response_schema(result) -> RunEventDrivenBacktestResponseSchema:
    return RunEventDrivenBacktestResponseSchema(
        summary=SummaryResponseSchema(**result.summary.__dict__),
        equity_curve=[SnapshotResponseSchema(**s.__dict__) for s in result.equity_curve],
        drawdown_curve=result.drawdown_curve,
        trades=[TradeResponseSchema(**t.__dict__) for t in result.trades],
        orders=[OrderResponseSchema(**o.__dict__) for o in result.orders],
    )


def _to_decimal(value: float) -> Decimal:
    return Decimal(str(value))
