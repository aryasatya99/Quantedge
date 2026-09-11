from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval

BASE_TIME = datetime(2024, 1, 1, tzinfo=timezone.utc)


def make_candles(closes: list[float], symbol: str = "TEST") -> list[HistoricalPriceBar]:
    """
    Deterministic synthetic OHLCV candles: open == previous close (so a
    strategy that looked ahead to candle N's close instead of candle
    N+1's open would produce a DIFFERENT fill price than one using the
    correct open -- this makes look-ahead bugs directly observable in
    assertions, not just theoretically prevented).
    """
    candles = []
    prev_close = closes[0]
    for i, close in enumerate(closes):
        open_price = prev_close
        high = max(open_price, close) * 1.001
        low = min(open_price, close) * 0.999
        candles.append(
            HistoricalPriceBar(
                symbol=symbol,
                date=(BASE_TIME + timedelta(days=i)).date(),
                interval=PriceInterval.DAILY,
                open=Decimal(str(round(open_price, 6))),
                high=Decimal(str(round(high, 6))),
                low=Decimal(str(round(low, 6))),
                close=Decimal(str(round(close, 6))),
                adjusted_close=None,
                volume=1000,
                timestamp=BASE_TIME + timedelta(days=i),
            )
        )
        prev_close = close
    return candles


@pytest.fixture
def candles_factory():
    return make_candles
