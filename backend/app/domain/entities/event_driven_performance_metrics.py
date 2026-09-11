"""Domain Entity: EventDrivenPerformanceMetrics -- summary analytics for one EventDrivenBacktestRun."""

from dataclasses import dataclass


@dataclass(frozen=True)
class EventDrivenPerformanceMetrics:
    initial_capital: float
    final_equity: float
    total_return: float
    cagr: float
    annualized_return: float
    annualized_volatility: float
    max_drawdown: float
    max_drawdown_duration_bars: int
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    average_win: float
    average_loss: float
    profit_factor: float | None
    expectancy: float
    average_holding_period_bars: float
    benchmark_return: float | None = None
    excess_return: float | None = None
