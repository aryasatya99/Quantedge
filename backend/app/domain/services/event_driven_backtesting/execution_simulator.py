"""
Execution simulator: turns a market order's requested price into a
realistic fill.

BUY:  execution_price = requested_price * (1 + slippage)
SELL: execution_price = requested_price * (1 - slippage)

Commission is charged on the executed notional (execution_price *
quantity) at `commission_rate`. Both costs reduce cash on a BUY and
reduce proceeds on a SELL -- see EventDrivenBacktestEngine for how
this is applied to cash/PnL.
"""

from decimal import Decimal

from app.domain.entities.event_driven_order import OrderSide


def apply_slippage(requested_price: Decimal, slippage_rate: Decimal, side: OrderSide) -> Decimal:
    if side is OrderSide.BUY:
        return requested_price * (Decimal(1) + slippage_rate)
    return requested_price * (Decimal(1) - slippage_rate)


def calculate_commission(execution_price: Decimal, quantity: Decimal, commission_rate: Decimal) -> Decimal:
    return execution_price * quantity * commission_rate
