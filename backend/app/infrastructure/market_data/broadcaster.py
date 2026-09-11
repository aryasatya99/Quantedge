"""
Infrastructure: MarketDataBroadcaster

Menjembatani koneksi upstream Finnhub (FinnhubWebSocketClient, dikelola
secara lazy) dengan banyak koneksi WebSocket client Flutter.

Selain reference counting PER SYMBOL (subscribe/unsubscribe Finnhub
hanya saat symbol pertama/terakhir), broadcaster ini juga melacak
TOTAL subscriber di seluruh symbol -- saat total ini 0, koneksi upstream
Finnhub ditutup sepenuhnya (bukan cuma unsubscribe symbol), dan saat
ada subscriber baru pertama kali, koneksi dibuat ulang secara lazy.
"""

import logging
from collections import defaultdict

from fastapi import WebSocket

from app.infrastructure.market_data.finnhub_websocket_client import FinnhubWebSocketClient
from app.infrastructure.market_data.live_candle_aggregator import LiveCandleAggregator

logger = logging.getLogger(__name__)


class MarketDataBroadcaster:
    """Mengelola broadcast data trade dari Finnhub ke banyak client WebSocket."""

    def __init__(self, finnhub_client: FinnhubWebSocketClient) -> None:
        self._finnhub_client = finnhub_client
        self._subscribers: dict[str, set[WebSocket]] = defaultdict(set)
        # Subscriber candle live TERPISAH dari `_subscribers` (trade mentah)
        # -- keyed (symbol, timeframe) supaya satu client bisa subscribe
        # candle 1m DAN 5m untuk symbol yang sama tanpa saling menimpa.
        # Subscribe candle tetap memicu subscribe trade symbol yang sama
        # lewat `subscribe_client()` (reuse ref-counting Finnhub yang sudah
        # ada) -- candle TIDAK PERNAH dibangun dari sumber lain selain
        # trade real yang sama yang dipakai jalur trade mentah.
        self._candle_subscribers: dict[tuple[str, str], set[WebSocket]] = defaultdict(set)
        self._candle_aggregator = LiveCandleAggregator()
        self._finnhub_client.set_trade_callback(self._on_trade_received)

    def _total_subscriber_count(self) -> int:
        """Menghitung total subscriber di seluruh symbol (untuk deteksi idle)."""
        return sum(len(clients) for clients in self._subscribers.values())

    async def subscribe_client(self, websocket: WebSocket, symbol: str) -> None:
        """Mendaftarkan client WebSocket untuk menerima update symbol tertentu."""
        # SEBELUMNYA: `ensure_connected()` hanya dipanggil kalau
        # `was_idle` (dihitung sebelum await manapun). Ini race
        # condition nyata -- kalau subscriber SEBELUMNYA baru saja
        # disconnect dan `disconnect_if_idle()` (dipanggil dari task
        # lain) belum selesai menutup `_connection`/set ke None saat
        # `was_idle` dihitung, subscribe berikutnya mengira koneksi
        # masih hidup lalu `subscribe()` gagal kirim ke connection yang
        # sudah/sedang ditutup. `ensure_connected()` sendiri sudah
        # idempotent (langsung return kalau `is_connected` True), jadi
        # aman & murah dipanggil SETIAP kali, bukan hanya saat idle.
        await self._finnhub_client.ensure_connected()

        is_first_subscriber_for_symbol = len(self._subscribers[symbol]) == 0
        self._subscribers[symbol].add(websocket)

        if is_first_subscriber_for_symbol:
            await self._finnhub_client.subscribe(symbol)
            logger.info(f"Symbol baru di-subscribe ke Finnhub: {symbol}")

    async def unsubscribe_client(self, websocket: WebSocket, symbol: str) -> None:
        """Menghapus pendaftaran client WebSocket dari symbol tertentu."""
        self._subscribers[symbol].discard(websocket)

        if len(self._subscribers[symbol]) == 0:
            await self._finnhub_client.unsubscribe(symbol)
            del self._subscribers[symbol]
            logger.info(f"Symbol di-unsubscribe dari Finnhub (tidak ada client lagi): {symbol}")

        if self._total_subscriber_count() == 0:
            await self._finnhub_client.disconnect_if_idle()

    async def subscribe_client_candles(self, websocket: WebSocket, symbol: str, timeframe: str) -> None:
        """Mendaftarkan client untuk menerima update candle live (symbol, timeframe)."""
        # Reuse subscribe_client() supaya trade symbol ini benar-benar
        # mengalir dari Finnhub (candle tidak punya sumber data sendiri).
        await self.subscribe_client(websocket, symbol)
        self._candle_subscribers[(symbol, timeframe)].add(websocket)

    async def unsubscribe_client_candles(self, websocket: WebSocket, symbol: str, timeframe: str) -> None:
        """Menghapus pendaftaran client dari candle live (symbol, timeframe)."""
        self._candle_subscribers[(symbol, timeframe)].discard(websocket)
        if not self._candle_subscribers[(symbol, timeframe)]:
            del self._candle_subscribers[(symbol, timeframe)]
        await self.unsubscribe_client(websocket, symbol)

    async def remove_client_entirely(self, websocket: WebSocket) -> None:
        """Menghapus client dari SEMUA symbol/candle yang di-subscribe-nya."""
        symbols_to_check = list(self._subscribers.keys())
        for symbol in symbols_to_check:
            if websocket in self._subscribers[symbol]:
                await self.unsubscribe_client(websocket, symbol)

        candle_keys_to_check = list(self._candle_subscribers.keys())
        for key in candle_keys_to_check:
            self._candle_subscribers[key].discard(websocket)
            if not self._candle_subscribers[key]:
                del self._candle_subscribers[key]

    async def _on_trade_received(self, trade_data: dict) -> None:
        """Callback dipanggil FinnhubWebSocketClient setiap ada trade masuk."""
        for trade in trade_data.get("data", []):
            symbol = trade.get("s")
            if not symbol or symbol not in self._subscribers:
                continue

            # Debug-level saja (bukan info) -- trade tick bisa masuk
            # puluhan kali per detik untuk symbol crypto yang aktif,
            # jadi info-level akan membanjiri log produksi.
            logger.debug(f"Trade diterima untuk {symbol}, broadcast ke {len(self._subscribers[symbol])} client")

            dead_connections = set()
            for websocket in self._subscribers[symbol]:
                try:
                    await websocket.send_json(trade)
                except Exception:
                    dead_connections.add(websocket)

            for dead_ws in dead_connections:
                self._subscribers[symbol].discard(dead_ws)

            await self._update_candles_for_trade(symbol, trade)

    async def _update_candles_for_trade(self, symbol: str, trade: dict) -> None:
        """Memperbarui candle live untuk setiap timeframe yang di-subscribe untuk `symbol`, dari trade REAL ini."""
        price = trade.get("p")
        timestamp_ms = trade.get("t")
        volume = trade.get("v") or 0
        if price is None or timestamp_ms is None:
            return

        timeframes = [tf for (sym, tf) in self._candle_subscribers if sym == symbol]
        for timeframe in timeframes:
            key = (symbol, timeframe)
            subscribers = self._candle_subscribers.get(key)
            if not subscribers:
                continue

            current, finalized = self._candle_aggregator.on_trade(
                symbol, float(price), float(volume), int(timestamp_ms), timeframe
            )
            # Proof-of-latency log: this runs synchronously, in the same
            # call stack as the trade that triggered it -- no
            # timer/interval/polling in between (see broadcaster module
            # docstring / _listen() in FinnhubWebSocketClient).
            logger.debug(
                f"[LiveCandleUpdate] {symbol} {timeframe} "
                f"o={current.open} h={current.high} l={current.low} c={current.close} "
                f"closed_prev_bucket={finalized is not None}"
            )

            candle_events = [c for c in (finalized, current) if c is not None]
            dead_connections = set()
            for websocket in subscribers:
                for candle in candle_events:
                    try:
                        await websocket.send_json(
                            {
                                "type": "candle",
                                "symbol": candle.symbol,
                                "timeframe": candle.timeframe,
                                "t": candle.bucket_start_ms,
                                "o": candle.open,
                                "h": candle.high,
                                "l": candle.low,
                                "c": candle.close,
                                "v": candle.volume,
                                "closed": candle.closed,
                            }
                        )
                    except Exception:
                        dead_connections.add(websocket)
                        break

            for dead_ws in dead_connections:
                subscribers.discard(dead_ws)
