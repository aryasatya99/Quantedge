"""
Fake Provider: FakeHistoricalMarketDataProvider

Implementasi deterministik dari HistoricalMarketDataProvider untuk
testing -- data preset per symbol (bukan random), TANPA panggilan HTTP
sungguhan ke vendor mana pun.
"""

from datetime import date as date_type

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.exceptions.domain_exceptions import (
    HistoricalDataProviderUnavailableError,
    HistoricalMarketDataProviderError,
)
from app.domain.repositories.historical_market_data_provider import HistoricalMarketDataProvider
from app.domain.value_objects.stock_symbol import StockSymbol


class FakeHistoricalMarketDataProvider(HistoricalMarketDataProvider):
    """Provider in-memory deterministik, khusus untuk testing."""

    def __init__(self) -> None:
        self._bars: dict[str, list[HistoricalPriceBar]] = {}
        self._unavailable_symbols: set[str] = set()
        self._provider_error_symbols: set[str] = set()
        self.call_count = 0

    def set_bars(self, symbol: str, bars: list[HistoricalPriceBar]) -> None:
        self._bars[symbol.upper()] = bars

    def mark_unavailable(self, symbol: str) -> None:
        self._unavailable_symbols.add(symbol.upper())

    def mark_provider_error(self, symbol: str) -> None:
        """Symbol ini akan melempar HistoricalMarketDataProviderError (vendor terpasang tapi gagal)."""
        self._provider_error_symbols.add(symbol.upper())

    async def get_historical_prices(
        self,
        symbol: StockSymbol,
        start_date: date_type,
        end_date: date_type,
        interval: PriceInterval,
    ) -> list[HistoricalPriceBar]:
        self.call_count += 1
        symbol_str = str(symbol)

        if symbol_str in self._unavailable_symbols:
            raise HistoricalDataProviderUnavailableError(f"No data for {symbol_str}")
        if symbol_str in self._provider_error_symbols:
            raise HistoricalMarketDataProviderError(f"Provider error for {symbol_str}")

        bars = self._bars.get(symbol_str, [])
        return [
            b
            for b in bars
            if start_date <= b.date <= end_date and b.interval == interval
        ]
