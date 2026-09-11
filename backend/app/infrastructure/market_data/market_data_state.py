"""
Infrastructure: Market Data Application State

Menyimpan instance singleton FinnhubWebSocketClient dan
MarketDataBroadcaster yang dibuat sekali saat aplikasi startup,
dan dipakai bersama oleh seluruh request/koneksi WebSocket selama
aplikasi berjalan.

Pola ini (module-level mutable state) sengaja dipilih alih-alih
dependency injection FastAPI biasa, karena kedua object ini BUKAN
per-request -- keduanya harus persisten selama seluruh lifecycle
aplikasi, dibuat sekali saja.
"""

from app.infrastructure.market_data.broadcaster import MarketDataBroadcaster
from app.infrastructure.market_data.finnhub_websocket_client import FinnhubWebSocketClient

finnhub_ws_client: FinnhubWebSocketClient | None = None
market_data_broadcaster: MarketDataBroadcaster | None = None


def get_broadcaster() -> MarketDataBroadcaster:
    """Dependency FastAPI untuk mengakses broadcaster yang sudah diinisialisasi."""
    if market_data_broadcaster is None:
        raise RuntimeError("MarketDataBroadcaster belum diinisialisasi")
    return market_data_broadcaster
