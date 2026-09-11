"""
Fake Repository: FakeMarketDataRepository

Implementasi in-memory dari MarketDataRepository untuk keperluan unit
testing, TANPA memerlukan panggilan HTTP sungguhan ke Finnhub.
"""

from datetime import datetime, timezone

from app.domain.entities.quote import Quote
from app.domain.exceptions.domain_exceptions import MarketDataProviderError, QuoteNotFoundError
from app.domain.repositories.market_data_repository import MarketDataRepository
from app.domain.value_objects.stock_symbol import StockSymbol


class FakeMarketDataRepository(MarketDataRepository):
    """Implementasi in-memory MarketDataRepository, khusus untuk testing."""

    def __init__(self, prices: dict[str, float] | None = None) -> None:
        self._prices = prices or {}
        self._failing_symbols: set[str] = set()
        self._raise_provider_error_for: set[str] = set()

    def set_price(self, symbol: str, price: float) -> None:
        self._prices[symbol.upper()] = price

    def fail_quote_for(self, symbol: str) -> None:
        """Symbol ini akan melempar QuoteNotFoundError."""
        self._failing_symbols.add(symbol.upper())

    def raise_provider_error_for(self, symbol: str) -> None:
        """Symbol ini akan melempar MarketDataProviderError."""
        self._raise_provider_error_for.add(symbol.upper())

    async def get_quote(self, symbol: StockSymbol) -> Quote:
        symbol_str = str(symbol)
        if symbol_str in self._raise_provider_error_for:
            raise MarketDataProviderError(f"Provider error untuk {symbol_str}")
        if symbol_str in self._failing_symbols or symbol_str not in self._prices:
            raise QuoteNotFoundError(f"Quote tidak ditemukan untuk symbol: {symbol_str}")

        price = self._prices[symbol_str]
        return Quote(
            symbol=symbol,
            current_price=price,
            change=0.0,
            percent_change=0.0,
            high_price_today=price,
            low_price_today=price,
            open_price_today=price,
            previous_close=price,
            timestamp=datetime.now(timezone.utc),
        )

    async def search_symbol(self, query: str) -> list[dict]:
        return []
