"""
Fake Repository: FakeHistoricalPriceRepository

Implementasi in-memory dari HistoricalPriceRepository untuk unit
testing use case, TANPA PostgreSQL sungguhan.
"""

from datetime import date as date_type

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.repositories.historical_price_repository import HistoricalPriceRepository


class FakeHistoricalPriceRepository(HistoricalPriceRepository):
    """Implementasi in-memory HistoricalPriceRepository, khusus untuk testing."""

    def __init__(self) -> None:
        self._storage: dict[tuple[str, date_type, str], HistoricalPriceBar] = {}
        self.upsert_call_count = 0

    async def upsert_bars(self, bars: list[HistoricalPriceBar]) -> None:
        self.upsert_call_count += 1
        for bar in bars:
            key = (bar.symbol, bar.date, bar.interval.value)
            self._storage[key] = bar

    async def find_by_symbol_and_range(
        self,
        symbol: str,
        start_date: date_type,
        end_date: date_type,
        interval: PriceInterval,
    ) -> list[HistoricalPriceBar]:
        matches = [
            bar
            for (bar_symbol, bar_date, bar_interval), bar in self._storage.items()
            if bar_symbol == symbol
            and bar_interval == interval.value
            and start_date <= bar_date <= end_date
        ]
        return sorted(matches, key=lambda b: b.date)
