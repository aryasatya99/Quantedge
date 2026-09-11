"""
Presentation Schemas: Watchlist Request & Response
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class AddWatchlistItemRequestSchema(BaseModel):
    """Request body untuk POST /watchlist/items."""

    symbol: str = Field(..., min_length=1, max_length=20)


class WatchlistItemResponseSchema(BaseModel):
    """Response merepresentasikan satu watchlist item."""

    id: uuid.UUID
    symbol: str
    added_at: datetime


class MessageResponseSchema(BaseModel):
    """Response sederhana berisi pesan."""

    message: str
