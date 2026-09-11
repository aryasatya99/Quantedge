"""
RSI Mean Reversion strategy for the event-driven engine.

RSI < oversold   -> BUY
RSI > overbought -> SELL
otherwise        -> HOLD

Uses Wilder's smoothing (the standard RSI definition, same convention
as `technical_indicators_service.py`'s vectorized RSI), updated
incrementally per candle -- O(1) per candle.
"""

from app.domain.services.event_driven_backtesting.strategy import (
    EventDrivenStrategy,
    Signal,
    SignalAction,
    StrategyContext,
)


class RSIMeanReversionStrategy(EventDrivenStrategy):
    def __init__(self, rsi_period: int, oversold: float, overbought: float) -> None:
        if rsi_period <= 0:
            raise ValueError("rsi_period must be positive")
        if not (0 < oversold < overbought < 100):
            raise ValueError("Require 0 < oversold < overbought < 100")
        self._period = rsi_period
        self._oversold = oversold
        self._overbought = overbought
        self._prev_close: float | None = None
        self._gains: list[float] = []
        self._losses: list[float] = []
        self._avg_gain: float | None = None
        self._avg_loss: float | None = None

    def min_candles_required(self) -> int:
        return self._period + 1

    def _rsi_from_averages(self, avg_gain: float, avg_loss: float) -> float:
        if avg_gain == 0 and avg_loss == 0:
            return 50.0
        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        return 100.0 - (100.0 / (1.0 + rs))

    def on_candle(self, context: StrategyContext) -> Signal:
        close = float(context.current_candle.close)

        if self._prev_close is None:
            self._prev_close = close
            return Signal(SignalAction.HOLD, "warming up")

        change = close - self._prev_close
        self._prev_close = close
        gain = max(change, 0.0)
        loss = max(-change, 0.0)

        if self._avg_gain is None:
            self._gains.append(gain)
            self._losses.append(loss)
            if len(self._gains) < self._period:
                return Signal(SignalAction.HOLD, "warming up")
            self._avg_gain = sum(self._gains) / self._period
            self._avg_loss = sum(self._losses) / self._period
        else:
            self._avg_gain = (self._avg_gain * (self._period - 1) + gain) / self._period
            self._avg_loss = (self._avg_loss * (self._period - 1) + loss) / self._period

        rsi = self._rsi_from_averages(self._avg_gain, self._avg_loss)

        if rsi < self._oversold:
            return Signal(SignalAction.BUY, f"RSI {rsi:.2f} < oversold {self._oversold}")
        if rsi > self._overbought:
            return Signal(SignalAction.SELL, f"RSI {rsi:.2f} > overbought {self._overbought}")
        return Signal(SignalAction.HOLD, f"RSI {rsi:.2f} neutral")
