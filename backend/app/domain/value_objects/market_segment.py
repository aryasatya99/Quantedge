"""
Value Object: MarketSegment

Klasifikasi kelas aset/exchange dari SATU symbol kanonik, dipakai
seluruh app (use case, router, WebSocket) untuk tahu provider mana yang
relevan TANPA setiap layer menebak sendiri dari bentuk string symbol.

Format symbol kanonik yang dikenali:
- Crypto:      "BINANCE:<BASE><QUOTE>"  (mis. BINANCE:BTCUSDT)
- IDX equity:  "IDX:<TICKER>"           (mis. IDX:BBCA)
- US equity:   ticker polos tanpa prefix (mis. AAPL, MSFT)

IDX dikenali secara eksplisit di sini justru supaya router/use case bisa
menolaknya dengan jujur (UnsupportedMarketError) selama belum ada
provider IDX riil yang terpasang -- BUKAN untuk mencoba melayaninya
lewat Finnhub/Massive yang terbukti tidak mendukung IDX.
"""

from enum import Enum


class MarketSegment(str, Enum):
    CRYPTO = "CRYPTO"
    US_EQUITY = "US_EQUITY"
    IDX_EQUITY = "IDX_EQUITY"


def classify_symbol(canonical_symbol: str) -> MarketSegment:
    """Mengklasifikasikan symbol kanonik ke MarketSegment berdasarkan prefix exchange-nya."""
    normalized = canonical_symbol.strip().upper()
    if normalized.startswith("BINANCE:"):
        return MarketSegment.CRYPTO
    if normalized.startswith("IDX:"):
        return MarketSegment.IDX_EQUITY
    return MarketSegment.US_EQUITY


def is_idx_symbol(canonical_symbol: str) -> bool:
    return classify_symbol(canonical_symbol) is MarketSegment.IDX_EQUITY
