"""
EventDrivenPerformanceAnalyzer -- turns an EventDrivenBacktestRun into
EventDrivenPerformanceMetrics.

Every ratio is explicitly guarded against division-by-zero / undefined
cases so NaN or +-Infinity never reaches the API (deliberate contract,
matching the existing return-based BacktestingService's convention):

  - zero trades              -> win_rate/avg_win/avg_loss/expectancy = 0.0, profit_factor = None
  - zero volatility           -> sharpe/sortino = 0.0 (not NaN, not divide-by-zero)
  - zero downside deviation   -> sortino = 0.0
  - zero max_drawdown         -> calmar = 0.0 (never +Infinity)
  - no losing trades          -> profit_factor = None (never +Infinity)
  - single-bar backtest       -> cagr/annualized figures = 0.0 (elapsed_years == 0)
"""

import math
from datetime import datetime

from app.domain.entities.event_driven_backtest_run import EventDrivenBacktestRun
from app.domain.entities.event_driven_performance_metrics import EventDrivenPerformanceMetrics

_DAYS_PER_YEAR = 365.25


class EventDrivenPerformanceAnalyzer:
    def analyze(
        self,
        run: EventDrivenBacktestRun,
        *,
        periods_per_year: float,
        risk_free_rate: float = 0.0,
        benchmark_return: float | None = None,
    ) -> EventDrivenPerformanceMetrics:
        initial_capital = float(run.initial_capital)
        final_equity = float(run.final_equity)
        total_return = (final_equity / initial_capital - 1) if initial_capital > 0 else 0.0

        period_returns = [s.period_return for s in run.snapshots]
        elapsed_years = self._elapsed_years(run)

        cagr = self._cagr(final_equity, initial_capital, elapsed_years)
        volatility = self._annualized_volatility(period_returns, periods_per_year)
        max_dd, max_dd_duration = self._max_drawdown(run)
        sharpe = self._sharpe(period_returns, periods_per_year, risk_free_rate)
        sortino = self._sortino(period_returns, periods_per_year, risk_free_rate)
        calmar = (cagr / abs(max_dd)) if max_dd != 0 else 0.0

        trade_stats = self._trade_stats(run)

        excess_return = (total_return - benchmark_return) if benchmark_return is not None else None

        return EventDrivenPerformanceMetrics(
            initial_capital=initial_capital,
            final_equity=final_equity,
            total_return=total_return,
            cagr=cagr,
            annualized_return=cagr,
            annualized_volatility=volatility,
            max_drawdown=max_dd,
            max_drawdown_duration_bars=max_dd_duration,
            sharpe_ratio=sharpe,
            sortino_ratio=sortino,
            calmar_ratio=calmar,
            benchmark_return=benchmark_return,
            excess_return=excess_return,
            **trade_stats,
        )

    def _elapsed_years(self, run: EventDrivenBacktestRun) -> float:
        if len(run.snapshots) < 2:
            return 0.0
        start = self._as_datetime(run.snapshots[0].timestamp)
        end = self._as_datetime(run.snapshots[-1].timestamp)
        days = (end - start).total_seconds() / 86400.0
        return max(days, 0.0) / _DAYS_PER_YEAR

    @staticmethod
    def _as_datetime(value: datetime) -> datetime:
        return value

    def _cagr(self, final_equity: float, initial_capital: float, elapsed_years: float) -> float:
        if initial_capital <= 0 or elapsed_years <= 0 or final_equity <= 0:
            return 0.0
        return (final_equity / initial_capital) ** (1.0 / elapsed_years) - 1.0

    def _annualized_volatility(self, period_returns: list[float], periods_per_year: float) -> float:
        if len(period_returns) < 2:
            return 0.0
        mean = sum(period_returns) / len(period_returns)
        variance = sum((r - mean) ** 2 for r in period_returns) / (len(period_returns) - 1)
        return math.sqrt(variance) * math.sqrt(periods_per_year)

    def _max_drawdown(self, run: EventDrivenBacktestRun) -> tuple[float, int]:
        if not run.snapshots:
            return 0.0, 0
        max_dd = min((s.drawdown for s in run.snapshots), default=0.0)

        longest = 0
        current = 0
        for s in run.snapshots:
            if s.drawdown < 0:
                current += 1
                longest = max(longest, current)
            else:
                current = 0
        return max_dd, longest

    def _sharpe(
        self, period_returns: list[float], periods_per_year: float, risk_free_rate: float
    ) -> float:
        if len(period_returns) < 2:
            return 0.0
        rf_per_period = risk_free_rate / periods_per_year if periods_per_year > 0 else 0.0
        excess = [r - rf_per_period for r in period_returns]
        mean = sum(excess) / len(excess)
        variance = sum((r - mean) ** 2 for r in excess) / (len(excess) - 1)
        std = math.sqrt(variance)
        if std == 0:
            return 0.0
        return (mean / std) * math.sqrt(periods_per_year)

    def _sortino(
        self, period_returns: list[float], periods_per_year: float, risk_free_rate: float
    ) -> float:
        if len(period_returns) < 2:
            return 0.0
        rf_per_period = risk_free_rate / periods_per_year if periods_per_year > 0 else 0.0
        excess = [r - rf_per_period for r in period_returns]
        mean = sum(excess) / len(excess)
        downside = [min(r, 0.0) ** 2 for r in excess]
        downside_variance = sum(downside) / len(excess)
        downside_deviation = math.sqrt(downside_variance)
        if downside_deviation == 0:
            return 0.0
        return (mean / downside_deviation) * math.sqrt(periods_per_year)

    def _trade_stats(self, run: EventDrivenBacktestRun) -> dict:
        trades = run.trades
        total_trades = len(trades)
        if total_trades == 0:
            return {
                "total_trades": 0,
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate": 0.0,
                "average_win": 0.0,
                "average_loss": 0.0,
                "profit_factor": None,
                "expectancy": 0.0,
                "average_holding_period_bars": 0.0,
            }

        wins = [float(t.net_pnl) for t in trades if t.net_pnl > 0]
        losses = [float(t.net_pnl) for t in trades if t.net_pnl < 0]
        win_rate = len(wins) / total_trades
        average_win = sum(wins) / len(wins) if wins else 0.0
        average_loss = sum(losses) / len(losses) if losses else 0.0
        gross_loss = abs(sum(losses))
        profit_factor = (sum(wins) / gross_loss) if gross_loss > 0 else None
        expectancy = win_rate * average_win + (1 - win_rate) * average_loss
        average_holding_period_bars = sum(t.holding_period_bars for t in trades) / total_trades

        return {
            "total_trades": total_trades,
            "winning_trades": len(wins),
            "losing_trades": len(losses),
            "win_rate": win_rate,
            "average_win": average_win,
            "average_loss": average_loss,
            "profit_factor": profit_factor,
            "expectancy": expectancy,
            "average_holding_period_bars": average_holding_period_bars,
        }
