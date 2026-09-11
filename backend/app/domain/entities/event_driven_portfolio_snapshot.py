"""Domain Entity: PortfolioSnapshot (event-driven backtest) -- one point on the equity curve."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class PortfolioSnapshot:
    timestamp: datetime
    cash: Decimal
    position_value: Decimal
    total_equity: Decimal
    period_return: float
    cumulative_return: float
    drawdown: float
