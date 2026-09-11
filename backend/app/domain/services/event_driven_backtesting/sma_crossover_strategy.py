"""
SMA Crossover strategy for the event-driven engine.

fast SMA crosses ABOVE slow SMA -> BUY
fast SMA crosses BELOW slow SMA -> SELL
otherwise                       -> HOLD

Maintains rolling sums incrementally (O(1) per candle) instead of
recomputing the mean over the whole window every call, so a full
backtest over N candles stays O(N) rather than O(N * slow_period).
"""

from collections import deque

from app.domain.services.event_driven_backtesting.strategy import (
    EventDrivenStrategy,
    Signal,
    SignalAction,
    StrategyContext,
)


class SMACrossoverStrategy(EventDrivenStrategy):
    def __init__(self, fast_period: int, slow_period: int) -> None:
        if fast_period <= 0 or slow_period <= 0:
            raise ValueError("fast_period and slow_period must be positive")
        if fast_period >= slow_period:
            raise ValueError("fast_period must be strictly less than slow_period")
        self._fast_period = fast_period
        self._slow_period = slow_period
        self._fast_window: deque[float] = deque(maxlen=fast_period)
        self._slow_window: deque[float] = deque(maxlen=slow_period)
        self._fast_sum = 0.0
        self._slow_sum = 0.0
        self._prev_fast_above_slow: bool | None = None

    def min_candles_required(self) -> int:
        return self._slow_period

    def _push(self, window: deque[float], running_sum: float, value: float) -> float:
        if len(window) == window.maxlen:
            running_sum -= window[0]
        window.append(value)
        return running_sum + value

    def on_candle(self, context: StrategyContext) -> Signal:
        close = float(context.current_candle.close)
        self._fast_sum = self._push(self._fast_window, self._fast_sum, close)
        self._slow_sum = self._push(self._slow_window, self._slow_sum, close)

        if len(self._slow_window) < self._slow_period:
            return Signal(SignalAction.HOLD, "warming up")

        fast_sma = self._fast_sum / self._fast_period
        slow_sma = self._slow_sum / self._slow_period
        fast_above_slow = fast_sma > slow_sma

        signal = Signal(SignalAction.HOLD, "no crossover")
        if self._prev_fast_above_slow is not None:
            if fast_above_slow and not self._prev_fast_above_slow:
                signal = Signal(SignalAction.BUY, "fast SMA crossed above slow SMA")
            elif not fast_above_slow and self._prev_fast_above_slow:
                signal = Signal(SignalAction.SELL, "fast SMA crossed below slow SMA")

        self._prev_fast_above_slow = fast_above_slow
        return signal
