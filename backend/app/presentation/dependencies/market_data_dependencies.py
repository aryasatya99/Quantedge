"""
Dependency Injection: Market Data
"""

from app.core.config import get_settings
from app.infrastructure.market_data.finnhub_repository import FinnhubMarketDataRepository

settings = get_settings()


def get_market_data_repository() -> FinnhubMarketDataRepository:
    """Menyediakan instance FinnhubMarketDataRepository untuk REST endpoint."""
    return FinnhubMarketDataRepository(settings.FINNHUB_API_KEY, settings.FINNHUB_BASE_URL)
