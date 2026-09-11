"""
Repository Interface: MarketDataRepository
"""

from abc import ABC, abstractmethod

from app.domain.entities.quote import Quote
from app.domain.value_objects.stock_symbol import StockSymbol


class MarketDataRepository(ABC):
    """Kontrak abstrak untuk mengambil data quote pasar."""

    @abstractmethod
    async def get_quote(self, symbol: StockSymbol) -> Quote:
        """Mengambil quote terkini untuk satu symbol."""
        raise NotImplementedError

    @abstractmethod
    async def search_symbol(self, query: str) -> list[dict]:
        """Mencari symbol berdasarkan kata kunci (nama perusahaan/ticker)."""
        raise NotImplementedError
