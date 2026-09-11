"""
Explicit look-ahead-bias regression tests.

Core claim under test: a signal generated from candle N's CLOSE can
only ever be filled using candle N+1's OPEN -- never candle N's own
close, never any candle beyond N+1, and a signal on the very last
candle is never filled at all (there is no N+1).
"""

from decimal import Decimal

from app.domain.services.event_driven_backtesting.engine import EngineConfig, EventDrivenBacktestEngine
from app.domain.services.event_driven_backtesting.position_sizing import PositionSizingMethod
from app.domain.services.event_driven_backtesting.strategy import (
    EventDrivenStrategy,
    Signal,
    SignalAction,
    StrategyContext,
)

from .conftest import make_candles


class _BuyOnFirstCandleStrategy(EventDrivenStrategy):
    """Emits BUY exactly once, on the very first candle it sees, then always HOLD."""

    def __init__(self) -> None:
        self._fired = False

    def min_candles_required(self) -> int:
        return 1

    def on_candle(self, context: StrategyContext) -> Signal:
        if not self._fired:
            self._fired = True
            return Signal(SignalAction.BUY, "first candle")
        return Signal(SignalAction.HOLD)


class _BuyOnLastCandleStrategy(EventDrivenStrategy):
    """Emits BUY only on the final call (simulates a signal with no N+1 to fill on)."""

    def __init__(self, total_candles: int) -> None:
        self._total_candles = total_candles
        self._seen = 0

    def min_candles_required(self) -> int:
        return 1

    def on_candle(self, context: StrategyContext) -> Signal:
        self._seen += 1
        if self._seen == self._total_candles:
            return Signal(SignalAction.BUY, "last candle")
        return Signal(SignalAction.HOLD)


class _ContextShapeSpyStrategy(EventDrivenStrategy):
    """Records, for every call, exactly how many candles it was allowed to see."""

    def __init__(self) -> None:
        self.observed_lengths: list[int] = []
        self.observed_last_dates: list = []

    def min_candles_required(self) -> int:
        return 1

    def on_candle(self, context: StrategyContext) -> Signal:
        self.observed_lengths.append(len(context.candles))
        self.observed_last_dates.append(context.current_candle.date)
        return Signal(SignalAction.HOLD)


def _config(**overrides) -> EngineConfig:
    defaults = dict(
        initial_capital=Decimal("10000"),
        commission_rate=Decimal("0"),
        slippage_rate=Decimal("0"),
        position_sizing_method=PositionSizingMethod.FIXED_FRACTION,
        position_size=Decimal("1"),
    )
    defaults.update(overrides)
    return EngineConfig(**defaults)


def test_signal_from_candle_n_fills_at_candle_n_plus_1_open_not_candle_n_close():
    # Deliberately construct candles where candle N's close and candle
    # N+1's open GAP apart (e.g. a news-driven open), so "filled at N's
    # close" and "filled at N+1's open" are numerically distinguishable.
    candles = make_candles([100.0, 250.0, 90.0, 95.0, 97.0, 99.0])
    candles[1] = candles[1].__class__(
        symbol=candles[1].symbol,
        date=candles[1].date,
        interval=candles[1].interval,
        open=Decimal("777.0"),  # gaps far away from candles[0].close (100.0)
        high=candles[1].high,
        low=candles[1].low,
        close=candles[1].close,
        adjusted_close=candles[1].adjusted_close,
        volume=candles[1].volume,
        timestamp=candles[1].timestamp,
    )

    engine = EventDrivenBacktestEngine(_BuyOnFirstCandleStrategy(), _config())
    run = engine.run(candles)

    assert len(run.orders) == 1
    order = run.orders[0]
    assert order.status.value == "FILLED"

    assert candles[0].close != candles[1].open
    assert order.execution_price == candles[1].open  # slippage=0 in this config
    assert order.execution_price != candles[0].close
    assert order.execution_price == Decimal("777.0")


def test_signal_on_final_candle_is_never_filled_no_lookahead_via_wraparound():
    closes = [100.0, 101.0, 102.0, 103.0, 104.0]
    candles = make_candles(closes)

    strategy = _BuyOnLastCandleStrategy(total_candles=len(candles))
    engine = EventDrivenBacktestEngine(strategy, _config())
    run = engine.run(candles)

    # No order is ever created for a signal on the last candle -- there
    # is no N+1 candle to legitimately fill it on, and the engine must
    # not wrap around to candle 0 or otherwise fabricate a fill.
    assert len(run.orders) == 0
    assert len(run.trades) == 0


def test_strategy_context_never_exposes_future_candles():
    closes = [float(100 + i) for i in range(30)]
    candles = make_candles(closes)

    spy = _ContextShapeSpyStrategy()
    engine = EventDrivenBacktestEngine(spy, _config())
    engine.run(candles)

    assert spy.observed_lengths == list(range(1, len(candles) + 1))
    assert spy.observed_last_dates == [c.date for c in candles]


def test_commission_and_slippage_use_execution_price_not_signal_price():
    closes = [100.0, 200.0, 300.0]
    candles = make_candles(closes)

    engine = EventDrivenBacktestEngine(
        _BuyOnFirstCandleStrategy(),
        _config(commission_rate=Decimal("0.01"), slippage_rate=Decimal("0.02")),
    )
    run = engine.run(candles)

    order = run.orders[0]
    expected_execution_price = candles[1].open * Decimal("1.02")
    assert order.execution_price == expected_execution_price
    expected_commission = expected_execution_price * order.quantity * Decimal("0.01")
    assert order.commission == expected_commission
