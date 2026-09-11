"""
Presentation Schemas: Historical Market Data Response
"""

from datetime import date, datetime

from pydantic import BaseModel


class HistoricalPriceBarResponseSchema(BaseModel):
    """Response satu bar OHLCV historis."""

    date: date
    open: float
    high: float
    low: float
    close: float
    adjusted_close: float | None
    volume: int
    # Presisi jam/menit -- WAJIB dipakai oleh client untuk interval
    # intraday (beberapa bar per hari punya `date` yang sama).
    timestamp: datetime | None = None


class HistoricalPricesResponseSchema(BaseModel):
    """Response GET /market-data/historical."""

    symbol: str
    interval: str
    bars: list[HistoricalPriceBarResponseSchema]
