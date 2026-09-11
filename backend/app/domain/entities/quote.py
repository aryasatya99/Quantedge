"""
Domain Entity: Quote
"""

from dataclasses import dataclass
from datetime import datetime

from app.domain.value_objects.stock_symbol import StockSymbol


@dataclass(frozen=True)
class Quote:
    """Merepresentasikan harga terkini suatu symbol."""

    symbol: StockSymbol
    current_price: float
    change: float
    percent_change: float
    high_price_today: float
    low_price_today: float
    open_price_today: float
    previous_close: float
    timestamp: datetime

    @property
    def is_up(self) -> bool:
        """True jika harga sedang naik dibanding penutupan sebelumnya."""
        return self.change > 0
