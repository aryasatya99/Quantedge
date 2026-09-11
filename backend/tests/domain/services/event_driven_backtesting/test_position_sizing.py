from decimal import Decimal

from app.domain.services.event_driven_backtesting.position_sizing import (
    PositionSizingMethod,
    calculate_target_quantity,
)


def test_fixed_fraction_sizes_off_equity():
    qty = calculate_target_quantity(
        method=PositionSizingMethod.FIXED_FRACTION,
        position_size=Decimal("0.10"),
        equity=Decimal("10000"),
        reference_price=Decimal("100"),
    )
    assert qty == Decimal("10.00000000")


def test_fixed_cash_ignores_equity():
    qty = calculate_target_quantity(
        method=PositionSizingMethod.FIXED_CASH,
        position_size=Decimal("1000"),
        equity=Decimal("999999"),
        reference_price=Decimal("50"),
    )
    assert qty == Decimal("20.00000000")


def test_zero_or_negative_reference_price_yields_zero_quantity():
    qty = calculate_target_quantity(
        method=PositionSizingMethod.FIXED_FRACTION,
        position_size=Decimal("0.10"),
        equity=Decimal("10000"),
        reference_price=Decimal("0"),
    )
    assert qty == Decimal(0)


def test_quantity_never_negative():
    qty = calculate_target_quantity(
        method=PositionSizingMethod.FIXED_CASH,
        position_size=Decimal("-500"),
        equity=Decimal("10000"),
        reference_price=Decimal("10"),
    )
    assert qty == Decimal(0)
