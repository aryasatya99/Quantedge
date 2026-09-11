"""
Domain Entity: Position (event-driven backtest)

V1 only supports LONG/FLAT (see brief: "Do not add short selling unless
the existing architecture already supports it cleanly" -- it does not,
so short selling is out of scope for V1). A position can never hold a
negative quantity.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum


class PositionState(str, Enum):
    FLAT = "FLAT"
    LONG = "LONG"


@dataclass
class Position:
    """Current open position for one symbol. FLAT means quantity == 0."""

    symbol: str
    state: PositionState = PositionState.FLAT
    quantity: Decimal = Decimal(0)
    average_entry_price: Decimal = Decimal(0)
    current_price: Decimal = Decimal(0)
    realized_pnl: Decimal = Decimal(0)
    entry_timestamp: datetime | None = None
    entry_commission: Decimal = Decimal(0)
    entry_slippage_cost: Decimal = Decimal(0)
    entry_order_id: int | None = None
    entry_bar_index: int | None = None

    @property
    def unrealized_pnl(self) -> Decimal:
        if self.state is PositionState.FLAT:
            return Decimal(0)
        return (self.current_price - self.average_entry_price) * self.quantity

    @property
    def market_value(self) -> Decimal:
        if self.state is PositionState.FLAT:
            return Decimal(0)
        return self.current_price * self.quantity

    def open_long(
        self,
        *,
        timestamp: datetime,
        quantity: Decimal,
        entry_price: Decimal,
        commission: Decimal,
        slippage_cost: Decimal,
        order_id: int,
        bar_index: int,
    ) -> None:
        if self.state is not PositionState.FLAT:
            raise ValueError("Cannot open a position while one is already open (no pyramiding in V1)")
        if quantity <= 0:
            raise ValueError("Position quantity must be positive")
        self.state = PositionState.LONG
        self.quantity = quantity
        self.average_entry_price = entry_price
        self.current_price = entry_price
        self.entry_timestamp = timestamp
        self.entry_commission = commission
        self.entry_slippage_cost = slippage_cost
        self.entry_order_id = order_id
        self.entry_bar_index = bar_index

    def close(self) -> None:
        self.state = PositionState.FLAT
        self.quantity = Decimal(0)
        self.average_entry_price = Decimal(0)
        self.entry_timestamp = None
        self.entry_commission = Decimal(0)
        self.entry_slippage_cost = Decimal(0)
        self.entry_order_id = None
        self.entry_bar_index = None

    def mark_to_market(self, price: Decimal) -> None:
        self.current_price = price
