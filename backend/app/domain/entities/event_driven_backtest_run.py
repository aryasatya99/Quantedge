"""Domain Entity: EventDrivenBacktestRun -- raw output of EventDrivenBacktestEngine.run(), before analytics."""

from dataclasses import dataclass, field
from decimal import Decimal

from app.domain.entities.event_driven_order import Order
from app.domain.entities.event_driven_portfolio_snapshot import PortfolioSnapshot
from app.domain.entities.event_driven_position import Position
from app.domain.entities.event_driven_trade import CompletedTrade


@dataclass
class EventDrivenBacktestRun:
    initial_capital: Decimal
    final_cash: Decimal
    final_position: Position
    orders: list[Order] = field(default_factory=list)
    trades: list[CompletedTrade] = field(default_factory=list)
    snapshots: list[PortfolioSnapshot] = field(default_factory=list)

    @property
    def final_equity(self) -> Decimal:
        if not self.snapshots:
            return self.initial_capital
        return self.snapshots[-1].total_equity
