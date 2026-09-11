"""
Unit Tests: BinanceHistoricalMarketDataProvider

Semua test menggunakan httpx.MockTransport -- TIDAK PERNAH memanggil
API Binance sungguhan. (A real, one-off `curl` call against the live
public Binance API was used only during manual audit to CONFIRM the
endpoint/interval support this provider assumes -- see the provider's
own module docstring -- never inside the automated test suite.)
"""

from datetime import date

import httpx
import pytest

from app.domain.entities.historical_price_bar import PriceInterval
from app.domain.exceptions.domain_exceptions import (
    HistoricalMarketDataProviderError,
    InvalidHistoricalRangeError,
)
from app.domain.value_objects.stock_symbol import StockSymbol
from app.infrastructure.historical_market_data.binance_historical_market_data_provider import (
    BinanceHistoricalMarketDataProvider,
    _binance_symbol_for,
)

BASE_URL = "https://api.binance.com"
SYMBOL = StockSymbol("BINANCE:BTCUSDT")
START = date(2026, 8, 1)
END = date(2026, 8, 2)


@pytest.fixture(autouse=True)
def _patch_httpx_client(monkeypatch):
    """Redirects httpx.AsyncClient to a MockTransport carried by the test-local handler."""
    handler_holder: dict = {}
    original_init = httpx.AsyncClient.__init__

    def patched_init(self, *args, **kwargs):
        if "transport" not in kwargs and handler_holder.get("handler") is not None:
            kwargs["transport"] = httpx.MockTransport(handler_holder["handler"])
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)
    yield handler_holder


def _kline(open_ms: int, o="100.0", h="105.0", low="99.0", c="102.0", v="12.5") -> list:
    # Real Binance kline shape: [openTime, open, high, low, close, volume,
    # closeTime, quoteVolume, trades, takerBuyBase, takerBuyQuote, ignore]
    return [open_ms, o, h, low, c, v, open_ms + 59_999, "0", 10, "0", "0", "0"]


TS_2026_08_01 = 1785283200000  # 2026-08-01T00:00:00Z (unix ms)


@pytest.mark.parametrize(
    "canonical,expected_binance_symbol",
    [
        ("BINANCE:BTCUSDT", "BTCUSDT"),
        ("BINANCE:ETHUSDT", "ETHUSDT"),
        ("AAPL", "AAPL"),  # non-crypto passthrough, never actually routed here in practice
    ],
)
def test_binance_symbol_for_strips_binance_prefix_only(canonical, expected_binance_symbol):
    assert _binance_symbol_for(canonical) == expected_binance_symbol


@pytest.mark.parametrize(
    "interval,expected_binance_interval",
    [
        (PriceInterval.ONE_MINUTE, "1m"),
        (PriceInterval.FIVE_MINUTE, "5m"),
        (PriceInterval.FIFTEEN_MINUTE, "15m"),
        (PriceInterval.THIRTY_MINUTE, "30m"),
        (PriceInterval.ONE_HOUR, "1h"),
        (PriceInterval.FOUR_HOUR, "4h"),
        (PriceInterval.DAILY, "1d"),
    ],
)
async def test_every_timeframe_maps_to_the_correct_binance_interval_param(
    _patch_httpx_client, interval, expected_binance_interval
):
    seen_urls = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return httpx.Response(200, json=[_kline(TS_2026_08_01)])

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, interval)

    assert f"interval={expected_binance_interval}" in seen_urls[0]
    assert f"symbol=BTCUSDT" in seen_urls[0]
    assert bars[0].interval == interval


async def test_ohlcv_mapping_is_correct(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[_kline(TS_2026_08_01, o="64000.5", h="64500.25", low="63800.1", c="64210.32", v="123.456")],
        )

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.ONE_HOUR)

    assert len(bars) == 1
    bar = bars[0]
    assert float(bar.open) == 64000.5
    assert float(bar.high) == 64500.25
    assert float(bar.low) == 63800.1
    assert float(bar.close) == 64210.32
    assert bar.volume == 123  # rounded to nearest whole unit
    assert bar.adjusted_close is None
    assert bar.symbol == "BINANCE:BTCUSDT"  # canonical symbol preserved, never rewritten


async def test_canonical_symbol_preserved_even_though_request_uses_bare_binance_symbol(
    _patch_httpx_client,
):
    seen_urls = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return httpx.Response(200, json=[_kline(TS_2026_08_01)])

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    assert "symbol=BTCUSDT" in seen_urls[0]  # request uses bare Binance symbol
    assert "BINANCE:" not in seen_urls[0]
    assert bars[0].symbol == "BINANCE:BTCUSDT"  # response keeps the canonical symbol


async def test_timestamp_preserves_minute_precision_not_just_date(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[_kline(TS_2026_08_01 + 61_000)])  # +1m1s

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.ONE_MINUTE)

    assert bars[0].timestamp is not None
    assert bars[0].timestamp.minute == 1
    assert bars[0].timestamp.second == 1


async def test_multiple_klines_map_in_order(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                _kline(TS_2026_08_01, c="100.0"),
                _kline(TS_2026_08_01 + 3_600_000, c="101.0"),
                _kline(TS_2026_08_01 + 7_200_000, c="102.0"),
            ],
        )

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.ONE_HOUR)

    assert [float(b.close) for b in bars] == [100.0, 101.0, 102.0]


async def test_paginates_past_the_1000_row_limit(_patch_httpx_client):
    page_sizes = [1000, 250]  # first page full (more data available), second page partial (done)
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        start_time = int(dict(pair.split("=") for pair in request.url.query.decode().split("&"))["startTime"])
        size = page_sizes[call_count]
        call_count += 1
        klines = [_kline(start_time + i * 60_000) for i in range(size)]
        return httpx.Response(200, json=klines)

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.ONE_MINUTE)

    assert call_count == 2
    assert len(bars) == 1250


async def test_empty_response_returns_empty_list(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[])

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    assert bars == []


async def test_400_unknown_symbol_returns_empty_list_not_an_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"code": -1121, "msg": "Invalid symbol."})

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    assert bars == []


async def test_429_rate_limit_raises_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"code": -1003, "msg": "Too many requests."})

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_418_ip_ban_raises_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(418, json={"code": -1003, "msg": "IP banned."})

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_malformed_json_raises_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not json")

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_unexpected_response_shape_raises_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": "object instead of list"})

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_invalid_date_range_raises_before_http_call(_patch_httpx_client):
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json=[])

    _patch_httpx_client["handler"] = handler
    provider = BinanceHistoricalMarketDataProvider(BASE_URL)

    with pytest.raises(InvalidHistoricalRangeError):
        await provider.get_historical_prices(SYMBOL, END, START, PriceInterval.DAILY)  # swapped

    assert called is False
