"""
Application DTOs untuk Historical Market Data Use Cases
"""

from dataclasses import dataclass
from datetime import date as date_type
from datetime import datetime

from app.domain.services.return_series_service import PriceField, ReturnType


@dataclass(frozen=True)
class GetHistoricalPricesInput:
    """Input untuk GetHistoricalMarketDataUseCase."""

    symbol: str
    start_date: date_type
    end_date: date_type
    interval: str = "DAILY"


@dataclass(frozen=True)
class HistoricalPriceBarOutput:
    """Output satu bar OHLCV."""

    date: date_type
    open: float
    high: float
    low: float
    close: float
    adjusted_close: float | None
    volume: int
    timestamp: datetime | None = None


@dataclass(frozen=True)
class GetHistoricalPricesOutput:
    """Output GetHistoricalMarketDataUseCase."""

    symbol: str
    interval: str
    bars: list[HistoricalPriceBarOutput]


@dataclass(frozen=True)
class GetReturnSeriesInput:
    """Input untuk GetReturnSeriesUseCase."""

    symbol: str
    start_date: date_type
    end_date: date_type
    interval: str = "DAILY"
    return_type: ReturnType = ReturnType.SIMPLE
    price_field: PriceField = PriceField.CLOSE


@dataclass(frozen=True)
class GetReturnSeriesOutput:
    """Output GetReturnSeriesUseCase -- returns[i] adalah return dari dates[i-1] ke dates[i]."""

    symbol: str
    return_type: ReturnType
    price_field: PriceField
    dates: list[date_type]
    returns: list[float]
