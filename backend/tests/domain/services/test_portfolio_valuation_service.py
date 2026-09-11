"""
Unit Tests: PortfolioValuationService
"""

import uuid
from decimal import Decimal

from app.domain.entities.holding import Holding
from app.domain.services.portfolio_valuation_service import PortfolioValuationService
from app.domain.value_objects.stock_symbol import StockSymbol
from tests.fakes.fake_market_data_repository import FakeMarketDataRepository

USER_A = uuid.uuid4()


def _make_holding(symbol: str, quantity: str, average_buy_price: str) -> Holding:
    return Holding.create_new(
        user_id=USER_A,
        symbol=StockSymbol(symbol),
        quantity=Decimal(quantity),
        average_buy_price=Decimal(average_buy_price),
    )


class TestPortfolioValuationService:
    async def test_computes_value_for_holdings_with_known_prices(self):
        holdings = [_make_holding("AAPL", "10", "100")]
        market_data_repository = FakeMarketDataRepository()
        market_data_repository.set_price("AAPL", 150.0)

        valuation = await PortfolioValuationService.valuate(holdings, market_data_repository)

        assert valuation.portfolio_value == 1500.0
        assert valuation.data_complete is True
        assert valuation.prices["AAPL"] == 150.0

    async def test_excludes_holdings_with_unavailable_price_from_total(self):
        holdings = [_make_holding("AAPL", "10", "100"), _make_holding("UNKNOWN", "5", "50")]
        market_data_repository = FakeMarketDataRepository()
        market_data_repository.set_price("AAPL", 150.0)
        market_data_repository.fail_quote_for("UNKNOWN")

        valuation = await PortfolioValuationService.valuate(holdings, market_data_repository)

        assert valuation.portfolio_value == 1500.0
        assert valuation.data_complete is False
        assert valuation.prices["UNKNOWN"] is None

    async def test_empty_holdings_returns_zero_value(self):
        market_data_repository = FakeMarketDataRepository()

        valuation = await PortfolioValuationService.valuate([], market_data_repository)

        assert valuation.portfolio_value == 0.0
        assert valuation.data_complete is True
        assert valuation.prices == {}
