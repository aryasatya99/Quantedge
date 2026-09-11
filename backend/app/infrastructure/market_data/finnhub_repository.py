"""
Infrastructure Implementation: FinnhubMarketDataRepository

Implementasi konkret dari MarketDataRepository menggunakan Finnhub REST API.

Satu-satunya tempat di aplikasi yang tahu format response JSON milik
Finnhub secara spesifik -- kalau kita ganti provider di masa depan,
cukup buat implementasi baru (misalnya AlphaVantageMarketDataRepository)
tanpa menyentuh domain atau use case sama sekali.
"""

import logging
import time
from datetime import datetime, timezone

import httpx

from app.domain.entities.quote import Quote
from app.domain.exceptions.domain_exceptions import MarketDataProviderError, QuoteNotFoundError
from app.domain.repositories.market_data_repository import MarketDataRepository
from app.domain.value_objects.stock_symbol import StockSymbol

logger = logging.getLogger(__name__)

# Finnhub's generic /search endpoint only covers stocks/ETPs -- it does
# NOT return crypto trading pairs at all (confirmed: searching "BTC"
# returns things like the "GRAYSCALE BITCOIN MINI ETF" stock ticker,
# never the real Bitcoin pair). Crypto symbols live in a SEPARATE
# endpoint (/crypto/symbol?exchange=binance) that lists ALL symbols for
# an exchange with no query support, so we fetch+cache it once and
# filter client-side. Binance only, matching the ONE canonical crypto
# symbol format this app already assumes elsewhere (BINANCE:BTCUSDT).
_CRYPTO_EXCHANGE = "binance"
_CRYPTO_CACHE_TTL_SECONDS = 3600


class FinnhubMarketDataRepository(MarketDataRepository):
    """Implementasi MarketDataRepository menggunakan Finnhub REST API."""

    def __init__(self, api_key: str, base_url: str) -> None:
        self._api_key = api_key
        self._base_url = base_url
        self._crypto_symbols_cache: list[dict] | None = None
        self._crypto_symbols_cached_at: float = 0.0

    async def get_quote(self, symbol: StockSymbol) -> Quote:
        """Mengambil quote terkini untuk satu symbol dari endpoint /quote Finnhub."""
        url = f"{self._base_url}/quote"
        params = {"symbol": str(symbol), "token": self._api_key}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as exc:
            raise MarketDataProviderError(f"Gagal mengambil data dari Finnhub: {exc}") from exc

        # Finnhub mengembalikan semua nol jika symbol tidak ditemukan/tidak valid.
        if data.get("c") == 0 and data.get("pc") == 0:
            raise QuoteNotFoundError(f"Quote tidak ditemukan untuk symbol: {symbol}")

        return Quote(
            symbol=symbol,
            current_price=data["c"],
            change=data["d"] if data.get("d") is not None else 0.0,
            percent_change=data["dp"] if data.get("dp") is not None else 0.0,
            high_price_today=data["h"],
            low_price_today=data["l"],
            open_price_today=data["o"],
            previous_close=data["pc"],
            timestamp=datetime.fromtimestamp(data["t"], tz=timezone.utc),
        )

    async def search_symbol(self, query: str) -> list[dict]:
        """
        Mencari symbol berdasarkan kata kunci -- menggabungkan hasil
        stock/ETP dari endpoint /search Finnhub dengan hasil crypto
        (Binance) yang dicocokkan secara lokal terhadap
        /crypto/symbol?exchange=binance (lihat catatan di atas kelas
        ini). Crypto matches ditaruh DULUAN supaya query seperti "BTC"
        mengarahkan user ke pair riil (BINANCE:BTCUSDT) yang benar-benar
        bisa di-subscribe di WebSocket, bukan cuma stock ticker yang
        kebetulan bernama sama.
        """
        url = f"{self._base_url}/search"
        params = {"q": query, "token": self._api_key}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as exc:
            raise MarketDataProviderError(f"Gagal mencari symbol di Finnhub: {exc}") from exc

        results = data.get("result", [])
        stock_matches = [
            {
                "symbol": item.get("symbol"),
                "description": item.get("description"),
                "type": item.get("type"),
            }
            for item in results
        ]

        crypto_matches = await self._search_crypto_symbols(query)
        return crypto_matches + stock_matches

    async def _search_crypto_symbols(self, query: str) -> list[dict]:
        """Cocokkan `query` terhadap daftar symbol crypto Binance yang di-cache."""
        try:
            symbols = await self._get_crypto_symbols()
        except MarketDataProviderError:
            # Kegagalan mengambil daftar crypto TIDAK BOLEH menggagalkan
            # seluruh pencarian -- stock search di atas tetap berguna
            # sendirian.
            logger.warning("Gagal mengambil daftar symbol crypto Binance, dilewati.")
            return []

        needle = query.strip().upper()
        if not needle:
            return []

        matches = [
            item
            for item in symbols
            if needle in (item.get("symbol") or "").upper()
            or needle in (item.get("displaySymbol") or "").upper()
            or needle in (item.get("description") or "").upper()
        ]

        # Finnhub returns EVERY Binance pair containing the query as a
        # substring (e.g. searching "BTC" also matches "ZK/BTC",
        # "PNT/BTC", hundreds of altcoin-vs-BTC pairs) with no
        # relevance ranking -- without this, the actual asset a user
        # searched for (e.g. real Bitcoin, BINANCE:BTCUSDT) can be
        # buried hundreds of entries deep. Rank the base-asset's major
        # USD-quoted pair first, then other exact-base-asset pairs,
        # then everything else alphabetically, and cap the list so the
        # UI stays usable.
        major_quotes = ("USDT", "USDC", "USD", "BUSD")

        def _rank(item: dict) -> tuple[int, str]:
            symbol = (item.get("symbol") or "").removeprefix(f"{_CRYPTO_EXCHANGE.upper()}:")
            if symbol == f"{needle}USDT":
                return (0, symbol)
            if symbol.startswith(needle) and symbol[len(needle) :] in major_quotes:
                return (1, symbol)
            if symbol.startswith(needle):
                return (2, symbol)
            return (3, symbol)

        matches.sort(key=_rank)

        return [
            {
                "symbol": item.get("symbol"),
                "description": item.get("description"),
                "type": "Crypto",
            }
            for item in matches[:20]
        ]

    async def _get_crypto_symbols(self) -> list[dict]:
        """Daftar SEMUA symbol crypto Binance, di-cache di memori (TTL 1 jam)."""
        now = time.monotonic()
        if (
            self._crypto_symbols_cache is not None
            and now - self._crypto_symbols_cached_at < _CRYPTO_CACHE_TTL_SECONDS
        ):
            return self._crypto_symbols_cache

        url = f"{self._base_url}/crypto/symbol"
        params = {"exchange": _CRYPTO_EXCHANGE, "token": self._api_key}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as exc:
            raise MarketDataProviderError(
                f"Gagal mengambil daftar symbol crypto dari Finnhub: {exc}"
            ) from exc

        self._crypto_symbols_cache = data if isinstance(data, list) else []
        self._crypto_symbols_cached_at = now
        return self._crypto_symbols_cache
