"""
Application DTOs untuk Watchlist Use Cases
"""

import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AddWatchlistItemInput:
    """Input untuk AddWatchlistItemUseCase."""

    user_id: uuid.UUID
    symbol: str


@dataclass(frozen=True)
class WatchlistItemOutput:
    """Output merepresentasikan satu watchlist item."""

    id: uuid.UUID
    symbol: str
    added_at: datetime
