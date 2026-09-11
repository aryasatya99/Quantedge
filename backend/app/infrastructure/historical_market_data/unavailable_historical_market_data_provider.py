"""
Infrastructure Implementation: UnavailableHistoricalMarketDataProvider

TITIK INTEGRASI VENDOR HISTORIS RIIL -- BELUM ADA VENDOR YANG
TERPASANG.

Finnhub (satu-satunya vendor market data yang sudah terintegrasi di
aplikasi ini, lihat FinnhubMarketDataRepository) hanya menyediakan
quote real-time (`/quote`) dan pencarian symbol (`/search`) pada tier
yang dipakai aplikasi ini -- endpoint historical candle (`/stock/candle`)
Finnhub membutuhkan paid tier yang TIDAK terverifikasi tersedia untuk
project ini. Daripada mengarang response candle Finnhub yang tidak
pernah diuji terhadap API sungguhan (dilarang oleh brief task --
"DO NOT fabricate historical market data" & "do not invent an
implementation"), implementasi ini SENGAJA selalu melempar
HistoricalDataProviderUnavailableError dengan pesan yang jelas.

CARA MENGINTEGRASIKAN VENDOR RIIL DI MASA DEPAN:
1. Buat class baru, mis. `FinnhubHistoricalMarketDataProvider` atau
   `AlphaVantageHistoricalMarketDataProvider`, mengimplementasikan
   `HistoricalMarketDataProvider` (method `get_historical_prices`).
2. Terjemahkan response vendor menjadi list[HistoricalPriceBar] --
   JANGAN biarkan format vendor bocor ke domain layer.
3. Ganti binding di
   app/presentation/dependencies/historical_market_data_dependencies.py
   dari provider ini ke implementasi baru.
4. TIDAK ADA perubahan lain yang diperlukan -- seluruh use case
   (GetHistoricalMarketDataUseCase, GetReturnSeriesUseCase, dan
   integrasi Factor Model) sudah bergantung pada abstraksi
   HistoricalMarketDataProvider, bukan implementasi konkret ini.
"""

from datetime import date as date_type

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.exceptions.domain_exceptions import HistoricalDataProviderUnavailableError
from app.domain.repositories.historical_market_data_provider import HistoricalMarketDataProvider
from app.domain.value_objects.stock_symbol import StockSymbol


class UnavailableHistoricalMarketDataProvider(HistoricalMarketDataProvider):
    """Provider historis yang selalu melaporkan status tidak tersedia (belum ada vendor riil)."""

    async def get_historical_prices(
        self,
        symbol: StockSymbol,
        start_date: date_type,
        end_date: date_type,
        interval: PriceInterval,
    ) -> list[HistoricalPriceBar]:
        raise HistoricalDataProviderUnavailableError(
            f"Tidak ada vendor historical market data riil yang terpasang untuk {symbol}. "
            "Finnhub (vendor yang sudah terintegrasi di aplikasi ini) tidak menyediakan "
            "historical candle pada tier yang dipakai project ini. Lihat docstring "
            "UnavailableHistoricalMarketDataProvider untuk cara mengintegrasikan vendor riil."
        )
