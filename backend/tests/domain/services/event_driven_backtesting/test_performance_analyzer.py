import math
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.domain.entities.event_driven_backtest_run import EventDrivenBacktestRun
from app.domain.entities.event_driven_portfolio_snapshot import PortfolioSnapshot
from app.domain.entities.event_driven_position import Position
from app.domain.entities.event_driven_trade import CompletedTrade
from app.domain.services.event_driven_backtesting.performance_analyzer import (
    EventDrivenPerformanceAnalyzer,
)

BASE = datetime(2024, 1, 1, tzinfo=timezone.utc)
ANALYZER = EventDrivenPerformanceAnalyzer()


def _snapshot(day: int, equity: float, prev_equity: float, peak: float) -> PortfolioSnapshot:
    return PortfolioSnapshot(
        timestamp=BASE + timedelta(days=day),
        cash=Decimal(str(equity)),
        position_value=Decimal(0),
        total_equity=Decimal(str(equity)),
        period_return=(equity / prev_equity - 1) if prev_equity else 0.0,
        cumulative_return=(equity / 10000 - 1),
        drawdown=(equity / peak - 1) if peak else 0.0,
    )


def _run(snapshots, trades, initial_capital=Decimal("10000")) -> EventDrivenBacktestRun:
    return EventDrivenBacktestRun(
        initial_capital=initial_capital,
        final_cash=snapshots[-1].total_equity if snapshots else initial_capital,
        final_position=Position(symbol="TEST"),
        orders=[],
        trades=trades,
        snapshots=snapshots,
    )


def _isfinite(x) -> bool:
    return x is None or math.isfinite(x)


def test_zero_trades_produces_zero_win_rate_and_none_profit_factor_never_nan_or_inf():
    snapshots = [_snapshot(0, 10000, 10000, 10000), _snapshot(1, 10000, 10000, 10000)]
    run = _run(snapshots, trades=[])
    metrics = ANALYZER.analyze(run, periods_per_year=252)

    assert metrics.total_trades == 0
    assert metrics.win_rate == 0.0
    assert metrics.profit_factor is None
    assert metrics.expectancy == 0.0
    for value in (metrics.sharpe_ratio, metrics.sortino_ratio, metrics.calmar_ratio, metrics.cagr):
        assert _isfinite(value)


def test_zero_volatility_produces_zero_sharpe_and_sortino_not_nan():
    snapshots = [_snapshot(i, 10000, 10000, 10000) for i in range(10)]
    run = _run(snapshots, trades=[])
    metrics = ANALYZER.analyze(run, periods_per_year=252)

    assert metrics.sharpe_ratio == 0.0
    assert metrics.sortino_ratio == 0.0
    assert metrics.annualized_volatility == 0.0


def test_zero_max_drawdown_produces_zero_calmar_never_infinity():
    snapshots = [_snapshot(i, 10000 + i, 10000 + max(i - 1, 0), 10000 + i) for i in range(10)]
    run = _run(snapshots, trades=[])
    metrics = ANALYZER.analyze(run, periods_per_year=252)

    assert metrics.max_drawdown == 0.0
    assert metrics.calmar_ratio == 0.0
    assert _isfinite(metrics.calmar_ratio)


def _trade(net_pnl: float) -> CompletedTrade:
    return CompletedTrade(
        entry_timestamp=BASE,
        entry_price=Decimal("100"),
        exit_timestamp=BASE + timedelta(days=1),
        exit_price=Decimal("110") if net_pnl > 0 else Decimal("90"),
        quantity=Decimal("1"),
        gross_pnl=Decimal(str(net_pnl)),
        commission=Decimal("0"),
        slippage=Decimal("0"),
        net_pnl=Decimal(str(net_pnl)),
        return_pct=net_pnl / 100,
        holding_period_bars=1,
    )


def test_all_winning_trades_yields_none_profit_factor_no_losses_to_divide_by():
    trades = [_trade(10), _trade(20), _trade(5)]
    snapshots = [_snapshot(0, 10000, 10000, 10000), _snapshot(1, 10035, 10000, 10035)]
    run = _run(snapshots, trades)
    metrics = ANALYZER.analyze(run, periods_per_year=252)

    assert metrics.winning_trades == 3
    assert metrics.losing_trades == 0
    assert metrics.win_rate == 1.0
    assert metrics.profit_factor is None
    assert metrics.average_loss == 0.0


def test_all_losing_trades_yields_zero_profit_factor_never_negative_infinity():
    trades = [_trade(-10), _trade(-20), _trade(-5)]
    snapshots = [_snapshot(0, 10000, 10000, 10000), _snapshot(1, 9965, 10000, 10000)]
    run = _run(snapshots, trades)
    metrics = ANALYZER.analyze(run, periods_per_year=252)

    assert metrics.winning_trades == 0
    assert metrics.losing_trades == 3
    assert metrics.win_rate == 0.0
    assert metrics.profit_factor == 0.0
    assert metrics.average_win == 0.0
    assert _isfinite(metrics.profit_factor)


def test_single_snapshot_backtest_does_not_crash_and_returns_zero_annualized_figures():
    snapshots = [_snapshot(0, 10000, 10000, 10000)]
    run = _run(snapshots, trades=[])
    metrics = ANALYZER.analyze(run, periods_per_year=252)

    assert metrics.cagr == 0.0
    assert metrics.annualized_volatility == 0.0
    assert metrics.sharpe_ratio == 0.0


def test_benchmark_produces_excess_return_when_supplied():
    snapshots = [_snapshot(0, 10000, 10000, 10000), _snapshot(1, 11000, 10000, 11000)]
    run = _run(snapshots, trades=[])
    metrics = ANALYZER.analyze(run, periods_per_year=252, benchmark_return=0.05)

    assert metrics.benchmark_return == 0.05
    assert metrics.excess_return == metrics.total_return - 0.05


def test_no_benchmark_leaves_excess_return_none():
    snapshots = [_snapshot(0, 10000, 10000, 10000)]
    run = _run(snapshots, trades=[])
    metrics = ANALYZER.analyze(run, periods_per_year=252)

    assert metrics.benchmark_return is None
    assert metrics.excess_return is None
