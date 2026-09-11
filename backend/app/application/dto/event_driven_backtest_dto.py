"""Application DTOs for the event-driven backtest use case."""

from dataclasses import dataclass
from datetime import date as date_type
from decimal import Decimal
from typing import Any

from app.domain.value_objects.analysis_availability import AnalysisAvailability

TIMEFRAME_TO_INTERVAL: dict[str, str] = {
    "1m": "ONE_MINUTE",
    "5m": "FIVE_MINUTE",
    "15m": "FIFTEEN_MINUTE",
    "30m": "THIRTY_MINUTE",
    "1h": "ONE_HOUR",
    "4h": "FOUR_HOUR",
    "1D": "DAILY",
}


@dataclass(frozen=True)
class RunEventDrivenBacktestInput:
    symbol: str
    timeframe: str
    start_date: date_type
    end_date: date_type
    initial_capital: Decimal
    strategy: str
    strategy_parameters: dict[str, Any]
    commission: Decimal
    slippage: Decimal
    position_sizing_method: str
    position_size: Decimal
    benchmark: str | None = None


@dataclass(frozen=True)
class OrderOutput:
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


@dataclass(frozen=True)
class TradeOutput:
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


@dataclass(frozen=True)
class SnapshotOutput:
    timestamp: str
    cash: float
    position_value: float
    total_equity: float
    period_return: float
    cumulative_return: float
    drawdown: float


@dataclass(frozen=True)
class SummaryOutput:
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


@dataclass(frozen=True)
class RunEventDrivenBacktestResult:
    summary: SummaryOutput
    equity_curve: list[SnapshotOutput]
    drawdown_curve: list[float]
    trades: list[TradeOutput]
    orders: list[OrderOutput]


@dataclass(frozen=True)
class RunEventDrivenBacktestOutput:
    status: AnalysisAvailability
    result: RunEventDrivenBacktestResult | None
    reason: str | None
    observations_used: int
