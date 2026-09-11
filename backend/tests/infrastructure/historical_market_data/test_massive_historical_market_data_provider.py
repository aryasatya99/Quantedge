"""
Unit Tests: MassiveHistoricalMarketDataProvider

Semua test menggunakan httpx.MockTransport -- TIDAK PERNAH memanggil
API Massive sungguhan.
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
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
    _massive_ticker_for,
)

BASE_URL = "https://api.massive.com"
SYMBOL = StockSymbol("AAPL")
START = date(2026, 8, 1)
END = date(2026, 8, 7)


@pytest.fixture(autouse=True)
def _patch_httpx_client(monkeypatch, request):
    """Redirects httpx.AsyncClient to a MockTransport carried by the test-local provider."""
    handler_holder: dict = {}

    original_init = httpx.AsyncClient.__init__

    def patched_init(self, *args, **kwargs):
        if "transport" not in kwargs and handler_holder.get("handler") is not None:
            kwargs["transport"] = httpx.MockTransport(handler_holder["handler"])
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)
    yield handler_holder


def _aggs_response(results: list[dict], status: str = "OK") -> dict:
    return {
        "ticker": "AAPL",
        "queryCount": len(results),
        "resultsCount": len(results),
        "adjusted": True,
        "results": results,
        "status": status,
        "request_id": "test-request-id",
        "count": len(results),
    }


def _bar(t_ms: int, o=100.0, h=105.0, low=99.0, c=102.0, v=1000) -> dict:
    return {"t": t_ms, "o": o, "h": h, "l": low, "c": c, "v": v}


TS_2026_08_03 = 1785715200000  # 2026-08-03T00:00:00Z (unix ms)
TS_2026_08_04 = 1785801600000  # 2026-08-04T00:00:00Z


@pytest.mark.parametrize(
    "interval,expected_multiplier_timespan",
    [
        (PriceInterval.ONE_MINUTE, "1/minute"),
        (PriceInterval.FIVE_MINUTE, "5/minute"),
        (PriceInterval.FIFTEEN_MINUTE, "15/minute"),
        (PriceInterval.THIRTY_MINUTE, "30/minute"),
        (PriceInterval.ONE_HOUR, "1/hour"),
        (PriceInterval.FOUR_HOUR, "4/hour"),
    ],
)
async def test_intraday_intervals_use_correct_massive_multiplier_timespan(
    _patch_httpx_client, interval, expected_multiplier_timespan
):
    seen_urls = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return httpx.Response(200, json=_aggs_response([_bar(TS_2026_08_03)]))

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, interval)

    assert f"/v2/aggs/ticker/AAPL/range/{expected_multiplier_timespan}/" in seen_urls[0]
    assert bars[0].interval == interval
    assert bars[0].timestamp is not None


async def test_intraday_bar_preserves_precise_timestamp_not_just_date(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_aggs_response([_bar(TS_2026_08_03 + 61_000)]))

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.ONE_MINUTE)

    assert bars[0].timestamp.hour == 0
    assert bars[0].timestamp.minute == 1
    assert bars[0].date == date(2026, 8, 3)


async def test_successful_aapl_daily_request(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        assert "/v2/aggs/ticker/AAPL/range/1/day/2026-08-01/2026-08-07" in str(request.url)
        assert "apiKey=test-key" in str(request.url)
        return httpx.Response(200, json=_aggs_response([_bar(TS_2026_08_03)]))

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    assert len(bars) == 1
    assert bars[0].symbol == "AAPL"
    assert bars[0].date == date(2026, 8, 3)


async def test_multiple_bars_map_correctly(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_aggs_response(
                [_bar(TS_2026_08_03, o=100, h=105, low=99, c=102, v=1000), _bar(TS_2026_08_04, o=102, h=108, low=101, c=107, v=2000)]
            ),
        )

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    assert len(bars) == 2
    assert bars[0].date == date(2026, 8, 3)
    assert bars[1].date == date(2026, 8, 4)


async def test_timestamp_date_conversion(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_aggs_response([_bar(TS_2026_08_03)]))

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    assert bars[0].date == date(2026, 8, 3)


async def test_ohlcv_mapping(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=_aggs_response([_bar(TS_2026_08_03, o=100.5, h=110.25, low=99.75, c=105.1, v=123456)])
        )

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    bar = bars[0]
    assert float(bar.open) == pytest.approx(100.5)
    assert float(bar.high) == pytest.approx(110.25)
    assert float(bar.low) == pytest.approx(99.75)
    assert float(bar.close) == pytest.approx(105.1)
    assert bar.volume == 123456
    assert bar.adjusted_close is None


async def test_empty_response_returns_empty_list(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_aggs_response([]))

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    assert bars == []


async def test_http_401_raises_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"status": "ERROR", "error": "Unauthorized"})

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("bad-key", BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError, match="401"):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_http_403_raises_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"status": "ERROR", "error": "Forbidden"})

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError, match="403"):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_http_429_raises_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"status": "ERROR", "error": "Too Many Requests"})

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError, match="429"):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_timeout_raises_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError, match="Timeout"):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_network_failure_raises_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_malformed_json_raises_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not json{{{")

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError, match="JSON"):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_missing_result_fields_raises_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_aggs_response([{"t": TS_2026_08_03, "o": 100, "h": 105}]))

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError, match="field wajib"):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_invalid_ohlc_values_raise_provider_error(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=_aggs_response([{"t": TS_2026_08_03, "o": "not-a-number", "h": 105, "l": 99, "c": 102, "v": 100}])
        )

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_duplicate_dates_are_passed_through_for_validation_service(_patch_httpx_client):
    """
    Provider itself doesn't dedupe -- that's HistoricalPriceValidationService's job
    (validated separately). Here we just confirm both bars come through unmodified.
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=_aggs_response([_bar(TS_2026_08_03, c=102), _bar(TS_2026_08_03, c=103)])
        )

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    assert len(bars) == 2
    assert bars[0].date == bars[1].date == date(2026, 8, 3)


async def test_ascending_date_normalization(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_aggs_response([_bar(TS_2026_08_04), _bar(TS_2026_08_03)]),
        )

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    assert [b.date for b in bars] == [date(2026, 8, 4), date(2026, 8, 3)]


async def test_provider_error_status_raises(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"status": "ERROR", "error": "internal issue", "results": []})

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError, match="internal issue"):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_missing_api_key_raises_provider_error(_patch_httpx_client):
    provider = MassiveHistoricalMarketDataProvider("", BASE_URL)

    with pytest.raises(HistoricalMarketDataProviderError, match="MASSIVE_API_KEY"):
        await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)


async def test_invalid_date_range_raises_before_http_call(_patch_httpx_client):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json=_aggs_response([]))

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    with pytest.raises(InvalidHistoricalRangeError):
        await provider.get_historical_prices(SYMBOL, END, START, PriceInterval.DAILY)

    assert calls == []


async def test_not_found_status_returns_empty_list(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"status": "NOT_FOUND", "results": []})

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    assert bars == []


@pytest.mark.parametrize(
    ("canonical_symbol", "expected_massive_ticker"),
    [
        ("BINANCE:BTCUSDT", "X:BTCUSD"),
        ("BINANCE:ETHUSDT", "X:ETHUSD"),
        ("BINANCE:BTCUSD", "X:BTCUSD"),
        ("AAPL", "AAPL"),
        ("GOOGL", "GOOGL"),
    ],
)
def test_massive_ticker_for_translates_binance_crypto_symbols(canonical_symbol, expected_massive_ticker):
    assert _massive_ticker_for(canonical_symbol) == expected_massive_ticker


async def test_binance_btcusdt_request_uses_x_btcusd_massive_ticker(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        assert "X%3ABTCUSD" in url
        assert "BINANCE%3ABTCUSDT" not in url
        return httpx.Response(200, json=_aggs_response([_bar(TS_2026_08_03)]))

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(
        StockSymbol("BINANCE:BTCUSDT"), START, END, PriceInterval.DAILY
    )

    assert len(bars) == 1
    # Canonical symbol tagged on the returned bar must remain unchanged -- only the
    # upstream Massive URL is translated, never the domain/API-facing symbol.
    assert bars[0].symbol == "BINANCE:BTCUSDT"


async def test_binance_ethusdt_request_uses_x_ethusd_massive_ticker(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        assert "X%3AETHUSD" in url
        assert "BINANCE%3AETHUSDT" not in url
        return httpx.Response(200, json=_aggs_response([_bar(TS_2026_08_03)]))

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(
        StockSymbol("BINANCE:ETHUSDT"), START, END, PriceInterval.DAILY
    )

    assert bars[0].symbol == "BINANCE:ETHUSDT"


async def test_aapl_request_keeps_plain_ticker_unchanged(_patch_httpx_client):
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        assert "/v2/aggs/ticker/AAPL/range/" in url
        return httpx.Response(200, json=_aggs_response([_bar(TS_2026_08_03)]))

    _patch_httpx_client["handler"] = handler
    provider = MassiveHistoricalMarketDataProvider("test-key", BASE_URL)

    bars = await provider.get_historical_prices(SYMBOL, START, END, PriceInterval.DAILY)

    assert bars[0].symbol == "AAPL"
