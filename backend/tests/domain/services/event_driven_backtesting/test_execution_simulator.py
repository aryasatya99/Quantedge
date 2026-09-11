from decimal import Decimal

from app.domain.entities.event_driven_order import OrderSide
from app.domain.services.event_driven_backtesting.execution_simulator import (
    apply_slippage,
    calculate_commission,
)


def test_buy_slippage_increases_price():
    price = apply_slippage(Decimal("100"), Decimal("0.01"), OrderSide.BUY)
    assert price == Decimal("101.00")


def test_sell_slippage_decreases_price():
    price = apply_slippage(Decimal("100"), Decimal("0.01"), OrderSide.SELL)
    assert price == Decimal("99.00")


def test_zero_slippage_is_identity():
    assert apply_slippage(Decimal("100"), Decimal("0"), OrderSide.BUY) == Decimal("100")
    assert apply_slippage(Decimal("100"), Decimal("0"), OrderSide.SELL) == Decimal("100")


def test_commission_scales_with_notional():
    commission = calculate_commission(Decimal("100"), Decimal("10"), Decimal("0.001"))
    assert commission == Decimal("1.000")
