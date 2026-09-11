"""
Infrastructure: FinnhubWebSocketClient

Menjaga koneksi WebSocket ke Finnhub (upstream) SECARA LAZY -- koneksi
hanya dibuat saat ada subscriber, dan ditutup dengan sengaja saat tidak
ada subscriber sama sekali. Ini menghindari infinite reconnect loop yang
terjadi jika kita memaksa mempertahankan koneksi kosong (Finnhub secara
otomatis menutup koneksi tanpa subscription aktif).

Reconnect HANYA dilakukan secara eksplisit lewat ensure_connected(),
dipanggil oleh MarketDataBroadcaster saat ada client baru subscribe.
Tidak ada lagi auto-reconnect loop tanpa henti di background.
"""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable

import websockets
from websockets.asyncio.client import ClientConnection

logger = logging.getLogger(__name__)

TradeCallback = Callable[[dict], Awaitable[None]]


class FinnhubWebSocketClient:
    """Mengelola koneksi WebSocket upstream ke Finnhub secara lazy."""

    def __init__(self, api_key: str, ws_url: str) -> None:
        self._api_key = api_key
        self._ws_url = f"{ws_url}?token={api_key}"
        self._connection: ClientConnection | None = None
        self._subscribed_symbols: set[str] = set()
        self._on_trade_callback: TradeCallback | None = None
        self._listen_task: asyncio.Task | None = None
        self._intentionally_closed = False

    def set_trade_callback(self, callback: TradeCallback) -> None:
        """Mendaftarkan fungsi yang akan dipanggil setiap kali trade data masuk."""
        self._on_trade_callback = callback

    @property
    def is_connected(self) -> bool:
        """True jika koneksi WebSocket ke Finnhub sedang aktif."""
        return self._connection is not None and not self._connection.close_code

    async def ensure_connected(self) -> None:
        """
        Memastikan koneksi ke Finnhub aktif, membuat koneksi baru jika perlu.

        Dipanggil oleh MarketDataBroadcaster setiap kali ada client baru
        subscribe -- ini titik satu-satunya di mana koneksi (re)dibuat,
        BUKAN dari loop background otomatis.
        """
        if self.is_connected:
            return

        self._intentionally_closed = False
        self._connection = await websockets.connect(self._ws_url)
        self._listen_task = asyncio.create_task(self._listen())
        logger.info("Terhubung ke Finnhub WebSocket")

        # BUG ditemukan saat verifikasi reconnect manual: broadcaster
        # hanya memanggil subscribe(symbol) saat transisi "first
        # subscriber" (lihat MarketDataBroadcaster.subscribe_client).
        # Kalau koneksi upstream putus TIDAK disengaja lalu dibuat ulang
        # di sini, symbol yang sudah punya subscriber SEBELUM putus tidak
        # akan pernah memicu subscribe() lagi -- padahal koneksi baru ini
        # belum tahu apa-apa soal symbol tsb di sisi Finnhub. Client yang
        # masih "subscribed" jadi diam-diam berhenti menerima trade.
        # Kirim ulang subscribe untuk semua symbol yang secara logis
        # masih di-subscribe ke koneksi baru ini.
        for symbol in list(self._subscribed_symbols):
            await self._connection.send(json.dumps({"type": "subscribe", "symbol": symbol}))
        if self._subscribed_symbols:
            logger.info(f"Resubscribe {len(self._subscribed_symbols)} symbol setelah reconnect: {sorted(self._subscribed_symbols)}")

    async def disconnect_if_idle(self) -> None:
        """
        Menutup koneksi ke Finnhub SECARA SENGAJA jika tidak ada subscriber.

        Dipanggil oleh MarketDataBroadcaster saat jumlah total subscriber
        turun ke 0. Ini mencegah kita mempertahankan koneksi kosong yang
        akan ditutup paksa oleh Finnhub dan memicu reconnect loop.
        """
        self._intentionally_closed = True
        if self._listen_task:
            self._listen_task.cancel()
            self._listen_task = None
        if self._connection is not None:
            await self._connection.close()
            self._connection = None
        logger.info("Koneksi Finnhub WebSocket ditutup (tidak ada subscriber)")

    async def subscribe(self, symbol: str) -> None:
        """Subscribe ke symbol tertentu di Finnhub."""
        if symbol in self._subscribed_symbols:
            return
        if not self.is_connected:
            raise RuntimeError("WebSocket belum terhubung, panggil ensure_connected() dulu")

        await self._send_with_reconnect_retry(
            json.dumps({"type": "subscribe", "symbol": symbol})
        )
        self._subscribed_symbols.add(symbol)
        logger.info(f"Subscribed ke symbol: {symbol}")

    async def unsubscribe(self, symbol: str) -> None:
        """Unsubscribe dari symbol tertentu di Finnhub."""
        if symbol not in self._subscribed_symbols:
            return
        self._subscribed_symbols.discard(symbol)

        if not self.is_connected:
            return
        try:
            await self._send_with_reconnect_retry(
                json.dumps({"type": "unsubscribe", "symbol": symbol})
            )
        except websockets.ConnectionClosed:
            # Kalau koneksi sudah tertutup total, unsubscribe memang
            # tidak relevan lagi -- tidak perlu dianggap error.
            pass
        logger.info(f"Unsubscribed dari symbol: {symbol}")

    async def _send_with_reconnect_retry(self, message: str) -> None:
        """
        Kirim pesan lewat koneksi Finnhub, dengan SATU kali retry kalau
        ternyata koneksi sudah tertutup persis di antara pengecekan
        `is_connected` dan pemanggilan `send()` -- race condition nyata
        (TOCTOU) yang terlihat saat validasi manual: client lain
        disconnect & `disconnect_if_idle()` menutup koneksi tepat di
        celah waktu itu. Bukan reconnect tanpa batas -- cuma satu kali,
        supaya kegagalan yang genuinely persisten tetap naik sebagai
        error, bukan retry loop tak berujung.
        """
        try:
            assert self._connection is not None
            await self._connection.send(message)
        except websockets.ConnectionClosed:
            logger.warning(
                "Koneksi Finnhub tertutup tepat saat mengirim pesan (race condition) -- "
                "mencoba reconnect sekali."
            )
            self._connection = None
            await self.ensure_connected()
            assert self._connection is not None
            await self._connection.send(message)

    async def _listen(self) -> None:
        """
        Loop background yang mendengarkan pesan masuk dari Finnhub.

        TIDAK ADA lagi auto-reconnect di sini -- kalau koneksi terputus
        (baik disengaja lewat disconnect_if_idle, atau tidak disengaja
        misalnya network blip), loop ini cukup berhenti. Reconnect
        (jika memang masih dibutuhkan) akan terjadi lewat panggilan
        ensure_connected() berikutnya dari MarketDataBroadcaster.

        M22: setiap PESAN diproses dalam try/except SENDIRI (narrow --
        `Exception`, bukan `BaseException`) di sekitar parsing JSON dan
        callback trade. Sebelum ini, exception apa pun dari
        `_on_trade_callback` (mis. ValueError dari LiveCandleAggregator
        untuk timeframe yang tidak didukung) merambat keluar dari
        `async for` dan menghentikan task `_listen()` ini -- SATU
        koneksi upstream ini dipakai bersama SEMUA symbol/client, jadi
        satu trade/candle bermasalah mematikan live data untuk semua
        orang. `websockets.ConnectionClosed` di-raise ulang secara
        eksplisit dari blok callback supaya masih ditangani oleh
        `except websockets.ConnectionClosed` di bawah TANPA berubah
        perilakunya (reconnect-detection tetap sama persis).
        `asyncio.CancelledError` bukan subclass `Exception` (dari Python
        3.8+, ia subclass `BaseException` langsung) jadi TIDAK PERNAH
        tertangkap oleh `except Exception` manapun di sini -- perilaku
        cancellation tidak berubah.
        """
        try:
            assert self._connection is not None
            async for message in self._connection:
                try:
                    data = json.loads(message)
                except (TypeError, ValueError):
                    logger.warning(
                        f"Pesan Finnhub tidak bisa di-parse sebagai JSON, dilewati: {message!r}"
                    )
                    continue

                if data.get("type") == "trade" and self._on_trade_callback:
                    try:
                        await self._on_trade_callback(data)
                    except websockets.ConnectionClosed:
                        raise
                    except Exception:
                        logger.exception(
                            "Trade callback gagal memproses pesan Finnhub -- pesan ini "
                            f"dilewati, listener TETAP HIDUP untuk symbol/client lain: {data!r}"
                        )
        except websockets.ConnectionClosed:
            if not self._intentionally_closed:
                logger.warning(
                    "Koneksi Finnhub WebSocket terputus secara tidak terduga "
                    "(bukan karena idle). Reconnect akan terjadi otomatis "
                    "saat ada subscriber berikutnya."
                )
            self._connection = None
        except asyncio.CancelledError:
            pass
