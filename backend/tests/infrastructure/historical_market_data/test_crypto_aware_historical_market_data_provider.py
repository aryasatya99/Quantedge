"""
Unit Tests: CryptoAwareHistoricalMarketDataProvider

Verifies crypto symbols route to the crypto provider and everything
else routes to the default provider -- and that routing is driven by
`classify_symbol` (a symbol PATTERN, e.g. any "BINANCE:" symbol), never
a hardcoded allowlist of specific tickers like "only BTC".
"""

from datetime import date

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.stock_symbol import StockSymbol
from app.infrastructure.historical_market_data.crypto_aware_historical_market_data_provider import (
    CryptoAwareHistoricalMarketDataProvider,
)

START = date(2026, 8, 1)
END = date(2026, 8, 2)


class _RecordingProvider:
    def __init__(self, name: str) -> None:
        self.name = name
        self.calls: list[tuple] = []

    async def get_historical_prices(self, symbol, start_date, end_date, interval):
        self.calls.append((str(symbol), start_date, end_date, interval))
        return [
            HistoricalPriceBar(
                symbol=str(symbol),
                date=start_date,
                interval=interval,
                open=100,
                high=101,
                low=99,
                close=100.5,
                adjusted_close=None,
                volume=1,
                timestamp=None,
            )
        ]


def _router() -> tuple[CryptoAwareHistoricalMarketDataProvider, _RecordingProvider, _RecordingProvider]:
    default_provider = _RecordingProvider("default")
    crypto_provider = _RecordingProvider("crypto")
    router = CryptoAwareHistoricalMarketDataProvider(
        default_provider=default_provider, crypto_provider=crypto_provider
    )
    return router, default_provider, crypto_provider


async def test_btcusdt_routes_to_the_crypto_provider():
    router, default_provider, crypto_provider = _router()

    bars = await router.get_historical_prices(
        StockSymbol("BINANCE:BTCUSDT"), START, END, PriceInterval.DAILY
    )

    assert crypto_provider.calls == [("BINANCE:BTCUSDT", START, END, PriceInterval.DAILY)]
    assert default_provider.calls == []
    assert bars[0].symbol == "BINANCE:BTCUSDT"


async def test_a_different_crypto_symbol_also_routes_to_the_crypto_provider_not_hardcoded_to_btc():
    """Routing must be driven by the BINANCE: prefix pattern, not a hardcoded 'BTC only' check."""
    router, default_provider, crypto_provider = _router()

    await router.get_historical_prices(
        StockSymbol("BINANCE:ETHUSDT"), START, END, PriceInterval.ONE_HOUR
    )
    await router.get_historical_prices(
        StockSymbol("BINANCE:SOLUSDT"), START, END, PriceInterval.FIVE_MINUTE
    )

    assert len(crypto_provider.calls) == 2
    assert default_provider.calls == []


async def test_equity_symbol_routes_to_the_default_massive_provider():
    router, default_provider, crypto_provider = _router()

    bars = await router.get_historical_prices(
        StockSymbol("AAPL"), START, END, PriceInterval.DAILY
    )

    assert default_provider.calls == [("AAPL", START, END, PriceInterval.DAILY)]
    assert crypto_provider.calls == []
    assert bars[0].symbol == "AAPL"


async def test_every_intraday_interval_routes_correctly_for_both_asset_classes():
    router, default_provider, crypto_provider = _router()

    for interval in PriceInterval:
        await router.get_historical_prices(StockSymbol("BINANCE:BTCUSDT"), START, END, interval)
        await router.get_historical_prices(StockSymbol("MSFT"), START, END, interval)

    assert len(crypto_provider.calls) == len(list(PriceInterval))
    assert len(default_provider.calls) == len(list(PriceInterval))
    assert all(call[0] == "BINANCE:BTCUSDT" for call in crypto_provider.calls)
    assert all(call[0] == "MSFT" for call in default_provider.calls)
