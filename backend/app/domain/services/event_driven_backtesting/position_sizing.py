"""Position sizing methods for the event-driven engine. V1: fixed fraction of equity, or fixed cash amount."""

import decimal
from decimal import ROUND_DOWN, Decimal
from enum import Enum

# Long-running backtests (100k+ candles) can accumulate cash/equity
# Decimals with more significant digits than the default 28-digit
# context precision, which makes `.quantize()` raise InvalidOperation.
# 50 digits is comfortably enough headroom for any realistic backtest.
decimal.getcontext().prec = 50


class PositionSizingMethod(str, Enum):
    FIXED_FRACTION = "fixed_fraction"
    FIXED_CASH = "fixed_cash"


def calculate_target_quantity(
    *,
    method: PositionSizingMethod,
    position_size: Decimal,
    equity: Decimal,
    reference_price: Decimal,
) -> Decimal:
    """
    Quantity intended for a new BUY, sized off `equity`/`reference_price`
    known at signal time (candle N's close) -- the actual fill quantity
    may still be reduced by the execution simulator if candle N+1's open
    (plus slippage/commission) makes this notional unaffordable.
    """
    if reference_price <= 0:
        return Decimal(0)

    if method is PositionSizingMethod.FIXED_FRACTION:
        target_cash = equity * position_size
    elif method is PositionSizingMethod.FIXED_CASH:
        target_cash = position_size
    else:
        raise ValueError(f"Unsupported position sizing method: {method!r}")

    if target_cash <= 0:
        return Decimal(0)

    quantity = (target_cash / reference_price).quantize(Decimal("0.00000001"), rounding=ROUND_DOWN)
    return max(quantity, Decimal(0))
