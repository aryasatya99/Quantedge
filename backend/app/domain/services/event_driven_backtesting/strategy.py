"""
Strategy abstraction for the event-driven backtesting engine.

`StrategyContext.candles` is ALWAYS a prefix of the full candle series
ending at (and including) the candle currently being evaluated -- the
engine never hands a strategy any candle beyond "now". This is the
structural mechanism that makes look-ahead bias impossible at the
strategy layer: a `Strategy` cannot access `context.candles[-1]`'s
future because there is no future in the list it was given.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

from app.domain.entities.event_driven_position import Position
from app.domain.entities.historical_price_bar import HistoricalPriceBar


class SignalAction(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass(frozen=True)
class Signal:
    action: SignalAction
    reason: str = ""


class CandleWindow:
    """
    Read-only view over `full_candles[0:length]` -- O(1) to construct
    (no list copy), so handing a strategy "everything up to now" on
    every candle stays O(1) per call instead of O(i) (which would make
    a full N-candle backtest O(N^2)). Indexing/iteration beyond
    `length` is impossible by construction: this is also what makes it
    structurally impossible for a strategy to see future candles.
    """

    __slots__ = ("_full_candles", "_length")

    def __init__(self, full_candles: list[HistoricalPriceBar], length: int) -> None:
        self._full_candles = full_candles
        self._length = length

    def __len__(self) -> int:
        return self._length

    def __getitem__(self, index):
        if isinstance(index, slice):
            start, stop, step = index.indices(self._length)
            return self._full_candles[start:stop:step]
        if index < 0:
            index += self._length
        if not (0 <= index < self._length):
            raise IndexError("CandleWindow index out of range")
        return self._full_candles[index]

    def __iter__(self):
        return iter(self._full_candles[: self._length])


@dataclass(frozen=True)
class StrategyContext:
    """Everything a strategy is allowed to see when evaluating the current candle."""

    candles: CandleWindow
    position: Position

    @property
    def current_candle(self) -> HistoricalPriceBar:
        return self.candles[-1]

    @property
    def closes(self) -> list[Decimal]:
        return [c.close for c in self.candles]


class EventDrivenStrategy(ABC):
    """Strategy interface for the event-driven engine. Must be pure/stateless per call."""

    @abstractmethod
    def on_candle(self, context: StrategyContext) -> Signal:
        """Return a Signal using ONLY `context.candles` (never future data)."""

    @abstractmethod
    def min_candles_required(self) -> int:
        """Minimum number of candles needed before this strategy can produce a non-HOLD signal."""
