"""
Repository Interface: HistoricalMarketDataProvider

Abstraksi untuk mengambil data historis OHLCV dari VENDOR EKSTERNAL
(bukan dari database internal QuantEdge -- lihat
HistoricalPriceRepository untuk itu). Format response vendor apa pun
TIDAK BOLEH bocor ke domain layer -- implementasi konkret bertanggung
jawab menerjemahkan ke HistoricalPriceBar.
"""

from abc import ABC, abstractmethod
from datetime import date as date_type

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.stock_symbol import StockSymbol


class HistoricalMarketDataProvider(ABC):
    """Kontrak abstrak untuk mengambil data historis OHLCV dari vendor eksternal."""

    @abstractmethod
    async def get_historical_prices(
        self,
        symbol: StockSymbol,
        start_date: date_type,
        end_date: date_type,
        interval: PriceInterval,
    ) -> list[HistoricalPriceBar]:
        """
        Mengambil bar OHLCV historis untuk satu symbol dalam rentang
        [start_date, end_date] (inklusif) pada interval tertentu.

        Melempar HistoricalDataProviderUnavailableError jika tidak ada
        vendor riil yang terpasang (lihat
        UnavailableHistoricalMarketDataProvider).
        """
        raise NotImplementedError
