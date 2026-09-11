"""
Domain Entity: WatchlistItem

Merepresentasikan satu symbol yang ditambahkan user ke watchlist
pribadinya. Sengaja dibuat sederhana (tanpa data tambahan seperti
target price atau notes) untuk cakupan awal -- bisa diperluas nanti.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from app.domain.value_objects.stock_symbol import StockSymbol


@dataclass(frozen=True)
class WatchlistItem:
    """Merepresentasikan satu symbol dalam watchlist milik user."""

    id: uuid.UUID
    user_id: uuid.UUID
    symbol: StockSymbol
    added_at: datetime

    @staticmethod
    def create_new(user_id: uuid.UUID, symbol: StockSymbol) -> "WatchlistItem":
        """Factory method untuk membuat WatchlistItem baru."""
        return WatchlistItem(
            id=uuid.uuid4(),
            user_id=user_id,
            symbol=symbol,
            added_at=datetime.now(),
        )
