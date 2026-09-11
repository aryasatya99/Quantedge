"""
Presentation Schemas: Portfolio Request & Response
"""

import uuid
from decimal import Decimal

from pydantic import BaseModel, Field


class AddHoldingRequestSchema(BaseModel):
    """Request body untuk POST /portfolio/holdings."""

    symbol: str = Field(..., min_length=1, max_length=20, description="Kode symbol aset")
    quantity: Decimal = Field(..., gt=0, description="Jumlah unit yang dibeli")
    average_buy_price: Decimal = Field(..., gt=0, description="Harga rata-rata beli per unit")


class UpdateHoldingRequestSchema(BaseModel):
    """Request body untuk PUT /portfolio/holdings/{holding_id}."""

    quantity: Decimal = Field(..., gt=0, description="Jumlah unit baru")
    average_buy_price: Decimal = Field(..., gt=0, description="Harga rata-rata beli baru")


class HoldingResponseSchema(BaseModel):
    """Response merepresentasikan satu holding."""

    id: uuid.UUID
    symbol: str
    quantity: Decimal
    average_buy_price: Decimal
    total_cost: Decimal


class MessageResponseSchema(BaseModel):
    """Response sederhana berisi pesan (dipakai untuk delete)."""

    message: str
