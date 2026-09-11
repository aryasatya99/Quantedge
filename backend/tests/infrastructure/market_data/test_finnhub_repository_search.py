"""
Unit Tests: FinnhubMarketDataRepository.search_symbol

Verifies the live-BTC-chart bug fix: Finnhub's generic /search endpoint
only returns stocks/ETPs (e.g. searching "BTC" used to only surface the
"GRAYSCALE BITCOIN MINI ETF" stock ticker, never a real crypto pair).
search_symbol() must now ALSO search Binance crypto symbols
(/crypto/symbol) and rank the real Bitcoin/USDT pair
(BINANCE:BTCUSDT) first, while leaving normal stock search (e.g. AAPL)
unaffected.

All tests use httpx.MockTransport -- never call the real Finnhub API.
"""

import httpx
import pytest

from app.infrastructure.market_data.finnhub_repository import FinnhubMarketDataRepository

BASE_URL = "https://finnhub.io/api/v1"
API_KEY = "test-key"


@pytest.fixture(autouse=True)
def _patch_httpx_client(monkeypatch):
    handler_holder: dict = {}

    original_init = httpx.AsyncClient.__init__

    def patched_init(self, *args, **kwargs):
        if "transport" not in kwargs and handler_holder.get("handler") is not None:
            kwargs["transport"] = httpx.MockTransport(handler_holder["handler"])
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)
    yield handler_holder


_STOCK_SEARCH_RESULT = {
    "result": [
        {"symbol": "BTC", "description": "GRAYSCALE BITCOIN MINI ETF", "type": "ETP"},
    ]
}

_AAPL_SEARCH_RESULT = {
    "result": [
        {"symbol": "AAPL", "description": "APPLE INC", "type": "Common Stock"},
    ]
}

_CRYPTO_SYMBOLS = [
    {"symbol": "BINANCE:PNTBTC", "displaySymbol": "PNT/BTC", "description": "Binance PNT/BTC"},
    {"symbol": "BINANCE:BTCUSDT", "displaySymbol": "BTC/USDT", "description": "Binance BTC/USDT"},
    {"symbol": "BINANCE:BTCBUSD", "displaySymbol": "BTC/BUSD", "description": "Binance BTC/BUSD"},
    {"symbol": "BINANCE:ETHUSDT", "displaySymbol": "ETH/USDT", "description": "Binance ETH/USDT"},
]


def _make_repository(handler_holder: dict, handler) -> FinnhubMarketDataRepository:
    handler_holder["handler"] = handler
    return FinnhubMarketDataRepository(api_key=API_KEY, base_url=BASE_URL)


class TestSearchSymbolCrypto:
    @pytest.mark.asyncio
    async def test_btc_search_ranks_real_binance_btcusdt_pair_first(self, _patch_httpx_client):
        def handler(request: httpx.Request) -> httpx.Response:
            if "/search" in str(request.url):
                return httpx.Response(200, json=_STOCK_SEARCH_RESULT)
            if "/crypto/symbol" in str(request.url):
                return httpx.Response(200, json=_CRYPTO_SYMBOLS)
            raise AssertionError(f"Unexpected URL: {request.url}")

        repo = _make_repository(_patch_httpx_client, handler)
        results = await repo.search_symbol("BTC")

        assert results[0]["symbol"] == "BINANCE:BTCUSDT"
        assert results[0]["type"] == "Crypto"

    @pytest.mark.asyncio
    async def test_btc_search_still_includes_the_real_stock_result(self, _patch_httpx_client):
        def handler(request: httpx.Request) -> httpx.Response:
            if "/search" in str(request.url):
                return httpx.Response(200, json=_STOCK_SEARCH_RESULT)
            if "/crypto/symbol" in str(request.url):
                return httpx.Response(200, json=_CRYPTO_SYMBOLS)
            raise AssertionError(f"Unexpected URL: {request.url}")

        repo = _make_repository(_patch_httpx_client, handler)
        results = await repo.search_symbol("BTC")

        symbols = [r["symbol"] for r in results]
        assert "BTC" in symbols  # the real stock ticker is NOT dropped

    @pytest.mark.asyncio
    async def test_unrelated_crypto_pairs_are_not_ranked_above_btcusdt(self, _patch_httpx_client):
        def handler(request: httpx.Request) -> httpx.Response:
            if "/search" in str(request.url):
                return httpx.Response(200, json=_STOCK_SEARCH_RESULT)
            if "/crypto/symbol" in str(request.url):
                return httpx.Response(200, json=_CRYPTO_SYMBOLS)
            raise AssertionError(f"Unexpected URL: {request.url}")

        repo = _make_repository(_patch_httpx_client, handler)
        results = await repo.search_symbol("BTC")

        crypto_symbols = [r["symbol"] for r in results if r["type"] == "Crypto"]
        assert crypto_symbols[0] == "BINANCE:BTCUSDT"
        assert "BINANCE:PNTBTC" not in crypto_symbols[:2]

    @pytest.mark.asyncio
    async def test_normal_stock_search_unaffected_by_crypto_merge(self, _patch_httpx_client):
        def handler(request: httpx.Request) -> httpx.Response:
            if "/search" in str(request.url):
                return httpx.Response(200, json=_AAPL_SEARCH_RESULT)
            if "/crypto/symbol" in str(request.url):
                return httpx.Response(200, json=_CRYPTO_SYMBOLS)
            raise AssertionError(f"Unexpected URL: {request.url}")

        repo = _make_repository(_patch_httpx_client, handler)
        results = await repo.search_symbol("AAPL")

        assert results == [{"symbol": "AAPL", "description": "APPLE INC", "type": "Common Stock"}]

    @pytest.mark.asyncio
    async def test_crypto_symbol_list_is_cached_across_searches(self, _patch_httpx_client):
        call_counts = {"crypto": 0, "search": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            if "/search" in str(request.url):
                call_counts["search"] += 1
                return httpx.Response(200, json=_STOCK_SEARCH_RESULT)
            if "/crypto/symbol" in str(request.url):
                call_counts["crypto"] += 1
                return httpx.Response(200, json=_CRYPTO_SYMBOLS)
            raise AssertionError(f"Unexpected URL: {request.url}")

        repo = _make_repository(_patch_httpx_client, handler)
        await repo.search_symbol("BTC")
        await repo.search_symbol("ETH")

        assert call_counts["search"] == 2
        assert call_counts["crypto"] == 1  # cached after the first fetch

    @pytest.mark.asyncio
    async def test_crypto_fetch_failure_does_not_break_stock_search(self, _patch_httpx_client):
        def handler(request: httpx.Request) -> httpx.Response:
            if "/search" in str(request.url):
                return httpx.Response(200, json=_STOCK_SEARCH_RESULT)
            if "/crypto/symbol" in str(request.url):
                return httpx.Response(500, json={"error": "boom"})
            raise AssertionError(f"Unexpected URL: {request.url}")

        repo = _make_repository(_patch_httpx_client, handler)
        results = await repo.search_symbol("BTC")

        assert results == [{"symbol": "BTC", "description": "GRAYSCALE BITCOIN MINI ETF", "type": "ETP"}]


class TestSearchSymbolNeverFabricatesBareBtcusd:
    """
    M22 Phase 2/3 regression: the frontend symbol-search trace found
    that search_symbol() only ever returns symbols verbatim from
    Finnhub's real crypto/stock listings -- there is no code path that
    synthesizes, aliases, or displays a bare "BTCUSD" (no exchange
    prefix, no trailing "T") symbol. Whatever the search API returns is
    exactly what the Flutter search dialog displays AND sends onward
    (SearchSymbolDialog: `Text(result.symbol, ...)` / `_addSymbol(result.symbol)`
    -- no transformation in between). These tests lock that in: even
    when Finnhub's crypto listing contains USD/BUSD/USDC-quoted pairs
    alongside the real USDT pair, search_symbol() must never invent or
    substitute a "BTCUSD" string that wasn't literally present in
    Finnhub's own response.
    """

    @pytest.mark.asyncio
    async def test_search_result_symbols_are_always_verbatim_from_finnhub_never_fabricated(
        self, _patch_httpx_client
    ):
        crypto_symbols_with_multiple_quotes = [
            {"symbol": "BINANCE:BTCUSDT", "displaySymbol": "BTC/USDT", "description": "Binance BTC/USDT"},
            {"symbol": "BINANCE:BTCBUSD", "displaySymbol": "BTC/BUSD", "description": "Binance BTC/BUSD"},
            {"symbol": "BINANCE:BTCUSDC", "displaySymbol": "BTC/USDC", "description": "Binance BTC/USDC"},
        ]

        def handler(request: httpx.Request) -> httpx.Response:
            if "/search" in str(request.url):
                return httpx.Response(200, json={"result": []})
            if "/crypto/symbol" in str(request.url):
                return httpx.Response(200, json=crypto_symbols_with_multiple_quotes)
            raise AssertionError(f"Unexpected URL: {request.url}")

        repo = _make_repository(_patch_httpx_client, handler)
        results = await repo.search_symbol("BTC")

        symbols = {r["symbol"] for r in results}
        # Every result symbol must be one of the exact strings Finnhub
        # returned -- none synthesized, none with a quote-currency
        # stripped or substituted.
        assert symbols <= {"BINANCE:BTCUSDT", "BINANCE:BTCBUSD", "BINANCE:BTCUSDC"}
        assert "BTCUSD" not in symbols
        assert "BINANCE:BTCUSD" not in symbols

    @pytest.mark.asyncio
    async def test_bare_btcusd_is_not_returned_even_if_absent_from_finnhub_listing(
        self, _patch_httpx_client
    ):
        """If Finnhub's real Binance listing simply has no BTCUSD (non-T)
        pair at all (the expected case -- Binance spot has no such pair),
        search_symbol() must not fill the gap with a guessed/aliased
        entry; "not found" must mean genuinely absent from results."""
        def handler(request: httpx.Request) -> httpx.Response:
            if "/search" in str(request.url):
                return httpx.Response(200, json={"result": []})
            if "/crypto/symbol" in str(request.url):
                return httpx.Response(200, json=_CRYPTO_SYMBOLS)  # no BTCUSD entry, only BTCUSDT/BTCBUSD
            raise AssertionError(f"Unexpected URL: {request.url}")

        repo = _make_repository(_patch_httpx_client, handler)
        results = await repo.search_symbol("BTCUSD")

        symbols = {r["symbol"] for r in results}
        assert "BINANCE:BTCUSD" not in symbols
        assert "BTCUSD" not in symbols
