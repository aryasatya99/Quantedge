"""
Infrastructure Implementation: CryptoAwareHistoricalMarketDataProvider

Router HistoricalMarketDataProvider yang memilih provider konkret
berdasarkan MarketSegment dari symbol -- CRYPTO -> provider crypto
(Binance), selain itu -> provider default (Massive, dipakai equities).

Kenapa ini ada: sebelumnya SATU provider (Massive) dipakai untuk semua
asset class, dan Massive menerjemahkan symbol crypto
(`BINANCE:<BASE><QUOTE>`) ke ticker composite `X:<BASE>USD` -- venue
yang BERBEDA dari Finnhub/Binance yang dipakai live trade & quote
crypto, itulah akar penyebab selisih harga historical vs live untuk
crypto (lihat BinanceHistoricalMarketDataProvider docstring untuk audit
lengkap). Router ini membuat pemisahan venue EKSPLISIT di satu tempat,
BUKAN hardcode symbol tertentu (mis. "kalau BTC pakai Binance") --
SETIAP symbol yang diklasifikasikan CRYPTO (lihat
`classify_symbol`/MarketSegment, prefix "BINANCE:") ikut routing ini,
termasuk symbol crypto lain (ETH, SOL, dst), sementara equities TIDAK
disentuh sama sekali -- tetap 100% Massive seperti sebelumnya.
"""

from datetime import date as date_type

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.repositories.historical_market_data_provider import HistoricalMarketDataProvider
from app.domain.value_objects.market_segment import MarketSegment, classify_symbol
from app.domain.value_objects.stock_symbol import StockSymbol


class CryptoAwareHistoricalMarketDataProvider(HistoricalMarketDataProvider):
    """Routes crypto symbols to `crypto_provider`, everything else to `default_provider`."""

    def __init__(
        self,
        default_provider: HistoricalMarketDataProvider,
        crypto_provider: HistoricalMarketDataProvider,
    ) -> None:
        self._default_provider = default_provider
        self._crypto_provider = crypto_provider

    async def get_historical_prices(
        self,
        symbol: StockSymbol,
        start_date: date_type,
        end_date: date_type,
        interval: PriceInterval,
    ) -> list[HistoricalPriceBar]:
        provider = (
            self._crypto_provider
            if classify_symbol(str(symbol)) is MarketSegment.CRYPTO
            else self._default_provider
        )
        return await provider.get_historical_prices(symbol, start_date, end_date, interval)
