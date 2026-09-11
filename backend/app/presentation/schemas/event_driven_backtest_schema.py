"""Presentation Schemas: Event-Driven Backtest (POST /api/v1/backtests)"""

from datetime import date as date_type
from typing import Any

from pydantic import BaseModel, Field, model_validator

_VALID_TIMEFRAMES = {"1m", "5m", "15m", "30m", "1h", "4h", "1D"}
_VALID_STRATEGIES = {"sma_crossover", "ema_crossover", "rsi_mean_reversion"}
_VALID_SIZING_METHODS = {"fixed_fraction", "fixed_cash"}


class RunEventDrivenBacktestRequestSchema(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)
    timeframe: str
    start_date: date_type
    end_date: date_type
    initial_capital: float = Field(..., gt=0)
    strategy: str
    strategy_parameters: dict[str, Any] = Field(default_factory=dict)
    commission: float = Field(0.0, ge=0)
    slippage: float = Field(0.0, ge=0)
    position_sizing_method: str = "fixed_fraction"
    position_size: float = Field(1.0, gt=0)
    benchmark: str | None = None

    @model_validator(mode="after")
    def _validate(self) -> "RunEventDrivenBacktestRequestSchema":
        if self.start_date >= self.end_date:
            raise ValueError("start_date must be before end_date")
        if self.timeframe not in _VALID_TIMEFRAMES:
            raise ValueError(f"timeframe must be one of {sorted(_VALID_TIMEFRAMES)}")
        if self.strategy not in _VALID_STRATEGIES:
            raise ValueError(f"strategy must be one of {sorted(_VALID_STRATEGIES)}")
        if self.position_sizing_method not in _VALID_SIZING_METHODS:
            raise ValueError(f"position_sizing_method must be one of {sorted(_VALID_SIZING_METHODS)}")
        return self


class OrderResponseSchema(BaseModel):
    order_id: int
    timestamp: str
    symbol: str
    side: str
    quantity: float
    requested_price: float
    execution_price: float | None
    commission: float
    slippage: float
    status: str
    rejection_reason: str | None


class TradeResponseSchema(BaseModel):
    entry_timestamp: str
    entry_price: float
    exit_timestamp: str
    exit_price: float
    quantity: float
    gross_pnl: float
    commission: float
    slippage: float
    net_pnl: float
    return_pct: float
    holding_period_bars: int


class SnapshotResponseSchema(BaseModel):
    timestamp: str
    cash: float
    position_value: float
    total_equity: float
    period_return: float
    cumulative_return: float
    drawdown: float


class SummaryResponseSchema(BaseModel):
    initial_capital: float
    final_equity: float
    total_return: float
    cagr: float
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    max_drawdown: float
    max_drawdown_duration_bars: int
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    average_win: float
    average_loss: float
    profit_factor: float | None
    expectancy: float
    average_holding_period_bars: float
    benchmark_return: float | None
    excess_return: float | None


class RunEventDrivenBacktestResponseSchema(BaseModel):
    summary: SummaryResponseSchema
    equity_curve: list[SnapshotResponseSchema]
    drawdown_curve: list[float]
    trades: list[TradeResponseSchema]
    orders: list[OrderResponseSchema]


class RunEventDrivenBacktestEnvelopeSchema(BaseModel):
    """Top-level response: status/result/reason, matching the existing historical-data-backed analysis convention."""

    status: str
    result: RunEventDrivenBacktestResponseSchema | None
    reason: str | None
    observations_used: int
