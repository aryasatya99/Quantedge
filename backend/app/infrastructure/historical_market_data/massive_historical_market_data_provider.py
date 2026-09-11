"""
Infrastructure Implementation: MassiveHistoricalMarketDataProvider

Implementasi konkret dari HistoricalMarketDataProvider menggunakan
Massive REST API (endpoint aggregate OHLCV bergaya
`/v2/aggs/ticker/{symbol}/range/{multiplier}/{timespan}/{from}/{to}`,
diverifikasi manual mengembalikan HTTP 200 untuk AAPL). Satu-satunya
tempat di aplikasi yang tahu format response JSON milik Massive secara
spesifik -- domain/use case layer TIDAK PERNAH melihat bentuk response
vendor ini, hanya HistoricalPriceBar.

DAILY dan interval intraday (ONE_MINUTE/FIVE_MINUTE/FIFTEEN_MINUTE/
ONE_HOUR/FOUR_HOUR) didukung -- lihat `_SUPPORTED_INTERVALS` untuk
mapping ke multiplier/timespan Massive. Interval intraday TIDAK
di-cache ke database (lihat GetHistoricalMarketDataUseCase), selalu
fetch langsung dari Massive.
"""

import re
from datetime import date as date_type
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

import httpx

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.exceptions.domain_exceptions import (
    HistoricalMarketDataProviderError,
    InvalidHistoricalRangeError,
)
from app.domain.repositories.historical_market_data_provider import HistoricalMarketDataProvider
from app.domain.value_objects.stock_symbol import StockSymbol

_SUPPORTED_INTERVALS = {
    PriceInterval.ONE_MINUTE: ("1", "minute"),
    PriceInterval.FIVE_MINUTE: ("5", "minute"),
    PriceInterval.FIFTEEN_MINUTE: ("15", "minute"),
    PriceInterval.THIRTY_MINUTE: ("30", "minute"),
    PriceInterval.ONE_HOUR: ("1", "hour"),
    PriceInterval.FOUR_HOUR: ("4", "hour"),
    PriceInterval.DAILY: ("1", "day"),
}

_REQUIRED_RESULT_FIELDS = ("t", "o", "h", "l", "c", "v")

# Massive (Polygon-compatible aggregates API) uses a DIFFERENT crypto
# ticker format than Finnhub's WebSocket/quote symbols. Verified
# directly against the real API:
#   BINANCE:BTCUSDT -> Massive historical: 0 results / 404
#   X:BTCUSD         -> Massive historical: 365 real daily bars
# QuantEdge's canonical symbol (used by search/quote/WebSocket, and
# returned in the API response) stays "BINANCE:<BASE><QUOTE>" -- this
# regex ONLY changes what's sent to Massive's URL, never the symbol
# tagged on the returned bars or exposed anywhere else. Explicit and
# narrow: only recognized `BINANCE:<BASE>{USDT,USD,BUSD,USDC}` pairs
# are translated; anything else (stocks, unrecognized formats) passes
# through UNCHANGED -- no guessing, no fake mapping.
_BINANCE_CRYPTO_PATTERN = re.compile(r"^BINANCE:([A-Z0-9]+?)(USDT|USDC|BUSD|USD)$")


def _massive_ticker_for(canonical_symbol: str) -> str:
    """
    Menerjemahkan symbol kanonik (format Finnhub, mis. BINANCE:BTCUSDT)
    ke format ticker crypto Massive (mis. X:BTCUSD) HANYA untuk request
    ke Massive -- symbol kanonik yang dikembalikan ke caller/API TIDAK
    PERNAH diubah (lihat `_to_price_bar`, yang tetap memakai
    `symbol_str` asli). Symbol non-crypto (saham, dll.) dikembalikan
    apa adanya.
    """
    match = _BINANCE_CRYPTO_PATTERN.match(canonical_symbol)
    if match is None:
        return canonical_symbol
    base = match.group(1)
    return f"X:{base}USD"


class MassiveHistoricalMarketDataProvider(HistoricalMarketDataProvider):
    """Implementasi HistoricalMarketDataProvider menggunakan Massive REST API."""

    def __init__(self, api_key: str, base_url: str) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")

    async def get_historical_prices(
        self,
        symbol: StockSymbol,
        start_date: date_type,
        end_date: date_type,
        interval: PriceInterval,
    ) -> list[HistoricalPriceBar]:
        if start_date > end_date:
            raise InvalidHistoricalRangeError(
                f"start_date ({start_date}) tidak boleh lebih besar dari end_date ({end_date})"
            )

        if not self._api_key:
            raise HistoricalMarketDataProviderError(
                "MASSIVE_API_KEY tidak dikonfigurasi -- tidak bisa mengambil data dari Massive."
            )

        try:
            multiplier, timespan = _SUPPORTED_INTERVALS[interval]
        except KeyError as exc:
            raise HistoricalMarketDataProviderError(
                f"Interval {interval} tidak didukung oleh MassiveHistoricalMarketDataProvider."
            ) from exc

        symbol_str = str(symbol)
        provider_ticker = _massive_ticker_for(symbol_str)
        url = (
            f"{self._base_url}/v2/aggs/ticker/{quote(provider_ticker, safe='')}/range/"
            f"{multiplier}/{timespan}/{start_date.isoformat()}/{end_date.isoformat()}"
        )
        params = {"adjusted": "true", "sort": "asc", "apiKey": self._api_key}

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(url, params=params)
        except httpx.TimeoutException as exc:
            raise HistoricalMarketDataProviderError(
                f"Timeout saat mengambil data historis {symbol_str} dari Massive."
            ) from exc
        except httpx.RequestError as exc:
            raise HistoricalMarketDataProviderError(
                f"Gagal terhubung ke Massive saat mengambil data historis {symbol_str}: {exc}"
            ) from exc

        if response.status_code == 401:
            raise HistoricalMarketDataProviderError(
                "Autentikasi ke Massive gagal (401) -- MASSIVE_API_KEY tidak valid."
            )
        if response.status_code == 403:
            raise HistoricalMarketDataProviderError(
                "Akses ke Massive ditolak (403) -- kredensial tidak punya izin untuk endpoint ini."
            )
        if response.status_code == 429:
            raise HistoricalMarketDataProviderError(
                "Massive membatasi rate limit (429) -- coba lagi nanti."
            )

        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise HistoricalMarketDataProviderError(
                f"Massive mengembalikan error HTTP {response.status_code} untuk {symbol_str}: {exc}"
            ) from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise HistoricalMarketDataProviderError(
                f"Response Massive untuk {symbol_str} bukan JSON yang valid."
            ) from exc

        if not isinstance(data, dict):
            raise HistoricalMarketDataProviderError(
                f"Response Massive untuk {symbol_str} memiliki bentuk yang tidak terduga."
            )

        status = data.get("status")
        if status not in ("OK", "DELAYED"):
            if status == "NOT_FOUND":
                return []
            raise HistoricalMarketDataProviderError(
                f"Massive melaporkan status error untuk {symbol_str}: "
                f"{data.get('error') or data.get('message') or status!r}"
            )

        results = data.get("results")
        if results is None:
            return []
        if not isinstance(results, list):
            raise HistoricalMarketDataProviderError(
                f"Field 'results' pada response Massive untuk {symbol_str} bukan list."
            )

        bars: list[HistoricalPriceBar] = []
        for item in results:
            bars.append(self._to_price_bar(symbol_str, interval, item))

        return bars

    @staticmethod
    def _to_price_bar(symbol_str: str, interval: PriceInterval, item: object) -> HistoricalPriceBar:
        if not isinstance(item, dict):
            raise HistoricalMarketDataProviderError(
                f"Massive mengembalikan entri bar yang bukan object untuk {symbol_str}."
            )

        missing = [field for field in _REQUIRED_RESULT_FIELDS if field not in item]
        if missing:
            raise HistoricalMarketDataProviderError(
                f"Massive mengembalikan bar tanpa field wajib {missing} untuk {symbol_str}."
            )

        try:
            bar_timestamp = datetime.fromtimestamp(item["t"] / 1000, tz=timezone.utc)
        except (TypeError, ValueError, OSError, OverflowError) as exc:
            raise HistoricalMarketDataProviderError(
                f"Massive mengembalikan timestamp yang tidak valid untuk {symbol_str}: {item.get('t')!r}"
            ) from exc
        bar_date = bar_timestamp.date()

        try:
            open_ = Decimal(str(item["o"]))
            high = Decimal(str(item["h"]))
            low = Decimal(str(item["l"]))
            close = Decimal(str(item["c"]))
            volume = int(item["v"])
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise HistoricalMarketDataProviderError(
                f"Massive mengembalikan nilai OHLCV yang tidak valid untuk {symbol_str} pada {bar_date}: {exc}"
            ) from exc

        return HistoricalPriceBar(
            symbol=symbol_str,
            date=bar_date,
            interval=interval,
            open=open_,
            high=high,
            low=low,
            close=close,
            adjusted_close=None,
            volume=volume,
            timestamp=bar_timestamp,
        )
