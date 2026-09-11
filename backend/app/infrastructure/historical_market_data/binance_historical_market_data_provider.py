"""
Infrastructure Implementation: BinanceHistoricalMarketDataProvider

Implementasi HistoricalMarketDataProvider untuk CRYPTO menggunakan
Binance public REST klines API (`GET /api/v3/klines`) -- endpoint
market-data publik, TIDAK memerlukan API key.

KENAPA INI ADA (bukan Massive, bukan Finnhub) -- audit harga BTC
menemukan QuantEdge sebelumnya mencampur DUA venue berbeda untuk
crypto: live trade/quote dari Finnhub (real Binance trades, symbol
`BINANCE:<BASE><QUOTE>`), tapi historical candle dari Massive dengan
ticker `X:<BASE>USD` -- venue COMPOSITE/cross-exchange yang berbeda
dari Binance, itulah akar penyebab selisih harga live vs historical
untuk crypto (~$50 pada BTC saat audit).

Opsi "pindahkan historical crypto ke Finnhub juga" DIVERIFIKASI TIDAK
BISA dipakai: panggilan API riil ke `GET /crypto/candle` (dan
`/stock/candle`) pada FINNHUB_API_KEY yang terpasang mengembalikan
`{"error": "You don't have access to this resource."}` -- endpoint
candle Finnhub tidak termasuk plan yang aktif, untuk KEDUA asset class
(bukan spesifik crypto). Binance public klines API dipilih karena:
1. Venue-nya PERSIS SAMA dengan live trade Finnhub (keduanya real
   Binance), jadi historical & live crypto akhirnya konsisten.
2. Publik, tanpa API key/plan restriction apa pun.
3. Mendukung SEMUA resolusi yang QuantEdge butuhkan, termasuk 4h
   (`interval=4h`) -- diverifikasi manual lewat panggilan API riil,
   bukan diasumsikan dari dokumentasi.

Format response Binance TIDAK PERNAH bocor ke domain layer -- hanya
diterjemahkan ke HistoricalPriceBar di sini, sama seperti provider lain.
"""

from datetime import date as date_type
from datetime import datetime, time, timezone
from decimal import Decimal, InvalidOperation

import httpx

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.exceptions.domain_exceptions import (
    HistoricalMarketDataProviderError,
    InvalidHistoricalRangeError,
)
from app.domain.repositories.historical_market_data_provider import HistoricalMarketDataProvider
from app.domain.value_objects.stock_symbol import StockSymbol

# Binance kline interval strings -- verified manually against the real
# public API (including "4h", which Finnhub's candle resolutions don't
# even offer natively).
_SUPPORTED_INTERVALS: dict[PriceInterval, str] = {
    PriceInterval.ONE_MINUTE: "1m",
    PriceInterval.FIVE_MINUTE: "5m",
    PriceInterval.FIFTEEN_MINUTE: "15m",
    PriceInterval.THIRTY_MINUTE: "30m",
    PriceInterval.ONE_HOUR: "1h",
    PriceInterval.FOUR_HOUR: "4h",
    PriceInterval.DAILY: "1d",
}

# Binance caps each klines response at 1000 rows -- a wide date range
# at fine granularity (e.g. the widened 1m weekend-gap retry, see
# GetHistoricalMarketDataUseCase._INTRADAY_EMPTY_RESULT_WIDEN_DAYS) can
# need more rows than that in one shot, so requests are paginated by
# advancing `startTime` past the last returned candle. Capped at a
# fixed number of pages -- never an unbounded loop -- so a
# misbehaving/empty response can't spin forever.
_KLINES_LIMIT = 1000
_MAX_PAGES = 20


def _binance_symbol_for(canonical_symbol: str) -> str:
    """
    Menerjemahkan symbol kanonik (format Finnhub, mis.
    BINANCE:BTCUSDT) ke symbol Binance API (mis. BTCUSDT) HANYA untuk
    request ke Binance -- symbol kanonik yang dikembalikan ke
    caller/API TIDAK PERNAH diubah (lihat `_to_price_bar`, yang tetap
    memakai `symbol_str` asli), sama seperti pola
    `_massive_ticker_for` di MassiveHistoricalMarketDataProvider.
    """
    if canonical_symbol.startswith("BINANCE:"):
        return canonical_symbol.removeprefix("BINANCE:")
    return canonical_symbol


class BinanceHistoricalMarketDataProvider(HistoricalMarketDataProvider):
    """Implementasi HistoricalMarketDataProvider untuk crypto via Binance public klines API."""

    def __init__(self, base_url: str) -> None:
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

        try:
            binance_interval = _SUPPORTED_INTERVALS[interval]
        except KeyError as exc:
            raise HistoricalMarketDataProviderError(
                f"Interval {interval} tidak didukung oleh BinanceHistoricalMarketDataProvider."
            ) from exc

        symbol_str = str(symbol)
        binance_symbol = _binance_symbol_for(symbol_str)

        start_ms = int(
            datetime.combine(start_date, time.min, tzinfo=timezone.utc).timestamp() * 1000
        )
        end_ms = int(
            datetime.combine(end_date, time.max, tzinfo=timezone.utc).timestamp() * 1000
        )

        bars: list[HistoricalPriceBar] = []
        cursor_ms = start_ms
        for _ in range(_MAX_PAGES):
            page = await self._fetch_page(
                symbol_str=symbol_str,
                binance_symbol=binance_symbol,
                interval=interval,
                start_ms=cursor_ms,
                end_ms=end_ms,
            )
            if not page:
                break
            bars.extend(page)

            last_open_ms = int(page[-1][0])
            if len(page) < _KLINES_LIMIT or last_open_ms >= end_ms:
                break
            # Advance past the last candle's open time so the next page
            # doesn't re-fetch it.
            cursor_ms = last_open_ms + 1

        return [self._to_price_bar(symbol_str, interval, item) for item in bars]

    async def _fetch_page(
        self,
        *,
        symbol_str: str,
        binance_symbol: str,
        interval: PriceInterval,
        start_ms: int,
        end_ms: int,
    ) -> list[list]:
        url = f"{self._base_url}/api/v3/klines"
        params = {
            "symbol": binance_symbol,
            "interval": _SUPPORTED_INTERVALS[interval],
            "startTime": start_ms,
            "endTime": end_ms,
            "limit": _KLINES_LIMIT,
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(url, params=params)
        except httpx.TimeoutException as exc:
            raise HistoricalMarketDataProviderError(
                f"Timeout saat mengambil data historis {symbol_str} dari Binance."
            ) from exc
        except httpx.RequestError as exc:
            raise HistoricalMarketDataProviderError(
                f"Gagal terhubung ke Binance saat mengambil data historis {symbol_str}: {exc}"
            ) from exc

        if response.status_code == 400:
            # Binance returns 400 for an unknown/delisted symbol (e.g. a
            # crypto pair Binance doesn't actually list) -- honest empty
            # result, not a provider outage.
            return []
        if response.status_code == 429 or response.status_code == 418:
            raise HistoricalMarketDataProviderError(
                "Binance membatasi rate limit "
                f"({response.status_code}) saat mengambil data historis {symbol_str} -- coba lagi nanti."
            )

        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise HistoricalMarketDataProviderError(
                f"Binance mengembalikan error HTTP {response.status_code} untuk {symbol_str}: {exc}"
            ) from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise HistoricalMarketDataProviderError(
                f"Response Binance untuk {symbol_str} bukan JSON yang valid."
            ) from exc

        if not isinstance(data, list):
            raise HistoricalMarketDataProviderError(
                f"Response Binance untuk {symbol_str} memiliki bentuk yang tidak terduga."
            )

        return data

    @staticmethod
    def _to_price_bar(symbol_str: str, interval: PriceInterval, item: object) -> HistoricalPriceBar:
        if not isinstance(item, list) or len(item) < 6:
            raise HistoricalMarketDataProviderError(
                f"Binance mengembalikan entri kline yang tidak lengkap untuk {symbol_str}."
            )

        try:
            open_time_ms = int(item[0])
            bar_timestamp = datetime.fromtimestamp(open_time_ms / 1000, tz=timezone.utc)
        except (TypeError, ValueError, OSError, OverflowError) as exc:
            raise HistoricalMarketDataProviderError(
                f"Binance mengembalikan timestamp yang tidak valid untuk {symbol_str}: {item[0]!r}"
            ) from exc
        bar_date = bar_timestamp.date()

        try:
            open_ = Decimal(str(item[1]))
            high = Decimal(str(item[2]))
            low = Decimal(str(item[3]))
            close = Decimal(str(item[4]))
            # Binance's kline volume (index 5) is BASE-asset volume
            # (e.g. BTC, not USDT) with fractional precision --
            # HistoricalPriceBar.volume is an int, so this is rounded
            # to the nearest whole unit, consistent with how the rest
            # of the app already treats volume as an integer count.
            volume = round(float(item[5]))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise HistoricalMarketDataProviderError(
                f"Binance mengembalikan nilai OHLCV yang tidak valid untuk {symbol_str} pada {bar_date}: {exc}"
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
