"""
Application DTOs untuk Portfolio Use Cases
"""

import uuid
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class AddHoldingInput:
    """Input untuk AddHoldingUseCase."""

    user_id: uuid.UUID
    symbol: str
    quantity: Decimal
    average_buy_price: Decimal


@dataclass(frozen=True)
class UpdateHoldingInput:
    """Input untuk UpdateHoldingUseCase."""

    holding_id: uuid.UUID
    user_id: uuid.UUID
    quantity: Decimal
    average_buy_price: Decimal


@dataclass(frozen=True)
class HoldingOutput:
    """Output merepresentasikan satu holding, dikembalikan oleh use case."""

    id: uuid.UUID
    symbol: str
    quantity: Decimal
    average_buy_price: Decimal
    total_cost: Decimal
