"""
Domain Entity: Order (event-driven backtest)

A single MARKET order in the discrete, event-driven backtesting engine
(distinct from the existing return-based BacktestingService, which has
no concept of a discrete order at all). Orders are created from a
strategy signal generated at candle N's close and are always filled
using candle N+1's open -- see EventDrivenBacktestEngine for the exact
execution model and why this ordering prevents look-ahead bias.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum


class OrderSide(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderStatus(str, Enum):
    PENDING = "PENDING"
    FILLED = "FILLED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


@dataclass
class Order:
    """A single MARKET BUY/SELL order and its eventual fill outcome."""

    order_id: int
    created_at: datetime
    symbol: str
    side: OrderSide
    quantity: Decimal
    requested_price: Decimal
    status: OrderStatus = OrderStatus.PENDING
    execution_timestamp: datetime | None = None
    execution_price: Decimal | None = None
    commission: Decimal = Decimal(0)
    slippage_cost: Decimal = Decimal(0)
    rejection_reason: str | None = None
