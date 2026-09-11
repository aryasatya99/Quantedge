"""
Domain Entity: HistoricalPriceBar

Merepresentasikan satu bar OHLCV historis untuk satu symbol pada satu
titik waktu (date) dan satu interval (mis. DAILY). `adjusted_close`
bertipe nullable dan TIDAK PERNAH otomatis diisi dari `close` --
kalau provider/vendor tidak menyediakan adjusted price, field ini
harus tetap None secara eksplisit, bukan diam-diam disubstitusi
(lihat brief task Step 3).
"""

from dataclasses import dataclass
from datetime import date as date_type
from datetime import datetime
from decimal import Decimal
from enum import Enum


class PriceInterval(str, Enum):
    """
    Interval bar historis yang didukung.

    DAILY dipertahankan sebagai satu-satunya interval yang PERSISTEN
    (di-cache ke PostgreSQL, lihat PostgreSQLHistoricalPriceRepository
    -- constraint unique-nya (symbol, date, interval) memakai granularitas
    tanggal, bukan waktu, jadi tidak aman dipakai untuk >1 bar per hari).

    Interval intraday (ONE_MINUTE..FOUR_HOUR) diverifikasi manual real
    lewat Massive aggregates API (multiplier/timespan "minute"/"hour")
    dan SENGAJA tidak melalui cache-aside repository (lihat
    GetHistoricalMarketDataUseCase._fetch_and_persist) -- setiap request
    intraday selalu fetch langsung dari vendor supaya tidak perlu migrasi
    skema DB (kolom `date` -> `timestamp`) untuk fitur ini.
    """

    ONE_MINUTE = "ONE_MINUTE"
    FIVE_MINUTE = "FIVE_MINUTE"
    FIFTEEN_MINUTE = "FIFTEEN_MINUTE"
    THIRTY_MINUTE = "THIRTY_MINUTE"
    ONE_HOUR = "ONE_HOUR"
    FOUR_HOUR = "FOUR_HOUR"
    DAILY = "DAILY"


INTRADAY_INTERVALS = frozenset(
    {
        PriceInterval.ONE_MINUTE,
        PriceInterval.FIVE_MINUTE,
        PriceInterval.FIFTEEN_MINUTE,
        PriceInterval.THIRTY_MINUTE,
        PriceInterval.ONE_HOUR,
        PriceInterval.FOUR_HOUR,
    }
)


@dataclass(frozen=True)
class HistoricalPriceBar:
    """Satu bar OHLCV historis untuk satu symbol/date/interval."""

    symbol: str
    date: date_type
    interval: PriceInterval
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    adjusted_close: Decimal | None
    volume: int
    # Timestamp presisi (UTC, termasuk jam/menit) -- WAJIB diisi untuk
    # interval intraday supaya beberapa bar dalam satu hari yang sama
    # tidak kehilangan urutan waktunya saat direpresentasikan sebagai
    # `date`. Untuk DAILY tetap diisi (midnight UTC dari `date`) demi
    # konsistensi API, tapi `date` tetap sumber kebenaran untuk interval
    # itu. Default None HANYA untuk backward-compat construction lama
    # (test fixtures) yang belum diupdate -- provider real SELALU
    # mengisi field ini secara eksplisit.
    timestamp: datetime | None = None
