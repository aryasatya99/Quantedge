"""
Repository Interface: HistoricalPriceRepository

Abstraksi untuk PERSISTENCE (PostgreSQL) data historis OHLCV yang
sudah pernah diambil dari vendor -- terpisah dari
HistoricalMarketDataProvider (yang mengambil dari vendor eksternal).
Ini adalah lapisan "cache" permanen: sekali sebuah bar tersimpan,
tidak perlu diambil ulang dari vendor.
"""

from abc import ABC, abstractmethod
from datetime import date as date_type

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval


class HistoricalPriceRepository(ABC):
    """Kontrak abstrak untuk persistence HistoricalPriceBar di database internal."""

    @abstractmethod
    async def upsert_bars(self, bars: list[HistoricalPriceBar]) -> None:
        """
        Menyimpan/memperbarui bar historis secara idempotent -- bar
        dengan (symbol, date, interval) yang sama akan di-overwrite
        (bukan menghasilkan duplikat), aman dipanggil berulang dengan
        data yang tumpang tindih.
        """
        raise NotImplementedError

    @abstractmethod
    async def find_by_symbol_and_range(
        self,
        symbol: str,
        start_date: date_type,
        end_date: date_type,
        interval: PriceInterval,
    ) -> list[HistoricalPriceBar]:
        """
        Mengambil bar tersimpan untuk satu symbol dalam rentang
        [start_date, end_date] (inklusif), terurut ascending by date.
        """
        raise NotImplementedError
