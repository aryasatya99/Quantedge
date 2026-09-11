from decimal import Decimal

from app.domain.entities.event_driven_position import PositionState
from app.domain.services.event_driven_backtesting.engine import EngineConfig, EventDrivenBacktestEngine
from app.domain.services.event_driven_backtesting.position_sizing import PositionSizingMethod
from app.domain.services.event_driven_backtesting.sma_crossover_strategy import SMACrossoverStrategy
from app.domain.services.event_driven_backtesting.strategy import (
    EventDrivenStrategy,
    Signal,
    SignalAction,
    StrategyContext,
)

from .conftest import make_candles


def _config(**overrides) -> EngineConfig:
    defaults = dict(
        initial_capital=Decimal("10000"),
        commission_rate=Decimal("0.001"),
        slippage_rate=Decimal("0.0005"),
        position_sizing_method=PositionSizingMethod.FIXED_FRACTION,
        position_size=Decimal("0.5"),
    )
    defaults.update(overrides)
    return EngineConfig(**defaults)


class _AlwaysHoldStrategy(EventDrivenStrategy):
    def min_candles_required(self) -> int:
        return 1

    def on_candle(self, context: StrategyContext) -> Signal:
        return Signal(SignalAction.HOLD)


class _AlternatingBuySellStrategy(EventDrivenStrategy):
    """BUY on candle index 0, SELL on candle index 2, then HOLD forever."""

    def __init__(self) -> None:
        self._index = -1

    def min_candles_required(self) -> int:
        return 1

    def on_candle(self, context: StrategyContext) -> Signal:
        self._index += 1
        if self._index == 0:
            return Signal(SignalAction.BUY)
        if self._index == 2:
            return Signal(SignalAction.SELL)
        return Signal(SignalAction.HOLD)


def test_empty_dataset_returns_flat_run_with_no_snapshots():
    engine = EventDrivenBacktestEngine(_AlwaysHoldStrategy(), _config())
    run = engine.run([])
    assert run.snapshots == []
    assert run.orders == []
    assert run.trades == []
    assert run.final_equity == run.initial_capital
    assert run.final_position.state is PositionState.FLAT


def test_single_candle_produces_one_snapshot_and_no_trade():
    candles = make_candles([100.0])
    engine = EventDrivenBacktestEngine(_AlwaysHoldStrategy(), _config())
    run = engine.run(candles)
    assert len(run.snapshots) == 1
    assert run.snapshots[0].total_equity == run.initial_capital
    assert run.orders == []


def test_multiple_candles_deterministic_execution_is_repeatable():
    candles = make_candles([100 + i * 0.7 for i in range(50)])

    def run_once():
        engine = EventDrivenBacktestEngine(SMACrossoverStrategy(fast_period=3, slow_period=8), _config())
        return engine.run(candles)

    run_a = run_once()
    run_b = run_once()

    assert run_a.final_equity == run_b.final_equity
    assert run_a.final_cash == run_b.final_cash
    assert len(run_a.trades) == len(run_b.trades)
    assert [o.execution_price for o in run_a.orders] == [o.execution_price for o in run_b.orders]


def test_cash_never_goes_negative_even_with_full_fraction_and_costs():
    candles = make_candles([100.0, 101.0, 102.0, 103.0, 104.0])
    engine = EventDrivenBacktestEngine(
        _AlternatingBuySellStrategy(),
        _config(position_sizing_method=PositionSizingMethod.FIXED_FRACTION, position_size=Decimal("1")),
    )
    run = engine.run(candles)
    assert run.final_cash >= 0
    for snapshot in run.snapshots:
        assert snapshot.cash >= 0


def test_buy_then_sell_closes_position_and_realizes_pnl():
    candles = make_candles([100.0, 105.0, 110.0, 115.0, 120.0])
    engine = EventDrivenBacktestEngine(_AlternatingBuySellStrategy(), _config(commission_rate=Decimal("0"), slippage_rate=Decimal("0")))
    run = engine.run(candles)

    assert len(run.trades) == 1
    assert run.final_position.state is PositionState.FLAT
    trade = run.trades[0]
    assert trade.exit_price > trade.entry_price
    assert trade.net_pnl > 0


def test_insufficient_cash_reduces_or_rejects_order_never_overspends():
    candles = make_candles([100.0, 100.0, 100.0])
    # position_size larger than 100% of equity is impossible via
    # FIXED_FRACTION (clamped implicitly by equity), so force an
    # unaffordable FIXED_CASH order far beyond initial capital instead.
    engine = EventDrivenBacktestEngine(
        _AlternatingBuySellStrategy(),
        _config(
            initial_capital=Decimal("100"),
            position_sizing_method=PositionSizingMethod.FIXED_CASH,
            position_size=Decimal("1000000"),
            commission_rate=Decimal("0.001"),
        ),
    )
    run = engine.run(candles)
    assert run.final_cash >= 0
    if run.orders:
        buy_order = run.orders[0]
        assert buy_order.execution_price * buy_order.quantity + buy_order.commission <= Decimal("100.01")
