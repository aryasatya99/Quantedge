"""
EMA Crossover strategy for the event-driven engine.

Same crossover logic as SMA, but with exponential moving averages.
Both EMAs are seeded with the first `period` closes' SMA (standard
EMA warm-up), then updated with the usual recurrence
`ema = close * k + ema_prev * (1 - k)`, `k = 2 / (period + 1)` --
O(1) per candle, no re-scan of history.
"""

from app.domain.services.event_driven_backtesting.strategy import (
    EventDrivenStrategy,
    Signal,
    SignalAction,
    StrategyContext,
)


class _EmaTracker:
    def __init__(self, period: int) -> None:
        self.period = period
        self._k = 2.0 / (period + 1)
        self._seed_values: list[float] = []
        self.value: float | None = None

    def update(self, close: float) -> float | None:
        if self.value is not None:
            self.value = close * self._k + self.value * (1 - self._k)
            return self.value

        self._seed_values.append(close)
        if len(self._seed_values) < self.period:
            return None
        self.value = sum(self._seed_values) / self.period
        return self.value


class EMACrossoverStrategy(EventDrivenStrategy):
    def __init__(self, fast_period: int, slow_period: int) -> None:
        if fast_period <= 0 or slow_period <= 0:
            raise ValueError("fast_period and slow_period must be positive")
        if fast_period >= slow_period:
            raise ValueError("fast_period must be strictly less than slow_period")
        self._fast = _EmaTracker(fast_period)
        self._slow = _EmaTracker(slow_period)
        self._slow_period = slow_period
        self._prev_fast_above_slow: bool | None = None

    def min_candles_required(self) -> int:
        return self._slow_period

    def on_candle(self, context: StrategyContext) -> Signal:
        close = float(context.current_candle.close)
        fast_ema = self._fast.update(close)
        slow_ema = self._slow.update(close)

        if fast_ema is None or slow_ema is None:
            return Signal(SignalAction.HOLD, "warming up")

        fast_above_slow = fast_ema > slow_ema
        signal = Signal(SignalAction.HOLD, "no crossover")
        if self._prev_fast_above_slow is not None:
            if fast_above_slow and not self._prev_fast_above_slow:
                signal = Signal(SignalAction.BUY, "fast EMA crossed above slow EMA")
            elif not fast_above_slow and self._prev_fast_above_slow:
                signal = Signal(SignalAction.SELL, "fast EMA crossed below slow EMA")

        self._prev_fast_above_slow = fast_above_slow
        return signal
