"""
Unit Tests: ListAvailableFactorsUseCase / AnalyzeFactorModelUseCase
"""

import uuid
from decimal import Decimal

import pytest

from app.application.dto.factor_model_dto import AnalyzeFactorModelInput
from app.application.use_cases.analyze_factor_model import AnalyzeFactorModelUseCase
from app.application.use_cases.list_available_factors import ListAvailableFactorsUseCase
from app.domain.entities.factor_model import FACTOR_CATALOG, FactorId, FactorStatus
from app.domain.entities.holding import Holding
from app.domain.exceptions.domain_exceptions import FactorValidationError
from app.domain.value_objects.stock_symbol import StockSymbol
from tests.fakes.fake_holding_repository import FakeHoldingRepository
from tests.fakes.fake_market_data_repository import FakeMarketDataRepository

USER_A = uuid.uuid4()
USER_B = uuid.uuid4()


def _make_holding(user_id, symbol, quantity, average_buy_price) -> Holding:
    return Holding.create_new(
        user_id=user_id,
        symbol=StockSymbol(symbol),
        quantity=Decimal(quantity),
        average_buy_price=Decimal(average_buy_price),
    )


class TestListAvailableFactorsUseCase:
    def test_returns_full_whitelist(self):
        result = ListAvailableFactorsUseCase().execute()

        assert len(result) == len(FACTOR_CATALOG)
        assert {r.factor_id for r in result} == set(FactorId)


class TestAnalyzeFactorModelUseCase:
    @pytest.fixture
    def holding_repository(self) -> FakeHoldingRepository:
        return FakeHoldingRepository()

    @pytest.fixture
    def market_data_repository(self) -> FakeMarketDataRepository:
        return FakeMarketDataRepository()

    @pytest.fixture
    def use_case(self, holding_repository, market_data_repository) -> AnalyzeFactorModelUseCase:
        return AnalyzeFactorModelUseCase(holding_repository, market_data_repository)

    async def test_includes_current_portfolio_value(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        market_data_repository.set_price("AAPL", 150.0)

        result = await use_case.execute(
            AnalyzeFactorModelInput(user_id=USER_A, factor_ids=[FactorId.MARKET])
        )

        assert result.portfolio_value == pytest.approx(1500.0)

    async def test_portfolio_value_zero_for_empty_portfolio(self, use_case):
        result = await use_case.execute(
            AnalyzeFactorModelInput(user_id=USER_A, factor_ids=[FactorId.MARKET])
        )

        assert result.portfolio_value == 0.0

    async def test_only_uses_requesting_users_holdings(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        await holding_repository.save(_make_holding(USER_B, "GOOGL", "3", "500"))
        market_data_repository.set_price("AAPL", 150.0)
        market_data_repository.set_price("GOOGL", 600.0)

        result = await use_case.execute(
            AnalyzeFactorModelInput(user_id=USER_A, factor_ids=[FactorId.MARKET])
        )

        assert result.portfolio_value == pytest.approx(1500.0)

    async def test_factors_unavailable_without_return_series(self, use_case):
        result = await use_case.execute(
            AnalyzeFactorModelInput(user_id=USER_A, factor_ids=[FactorId.MARKET, FactorId.SIZE])
        )

        assert all(f.status == FactorStatus.UNAVAILABLE for f in result.factors)
        assert result.total_factor_contribution == 0.0

    async def test_factors_available_with_return_series(self, use_case):
        asset_returns = [0.01, 0.02, -0.01, 0.03, -0.02, 0.015, 0.005, -0.005, 0.02, 0.01]
        market_returns = [0.008, 0.018, -0.008, 0.025, -0.015, 0.012, 0.004, -0.004, 0.018, 0.009]

        result = await use_case.execute(
            AnalyzeFactorModelInput(
                user_id=USER_A,
                factor_ids=[FactorId.MARKET],
                asset_returns=asset_returns,
                factor_returns={FactorId.MARKET: market_returns},
            )
        )

        assert result.factors[0].status == FactorStatus.AVAILABLE
        assert result.total_factor_contribution == result.factors[0].contribution

    async def test_unknown_factor_raises_validation_error(self, use_case):
        with pytest.raises(FactorValidationError):
            await use_case.execute(
                AnalyzeFactorModelInput(user_id=USER_A, factor_ids=["NOT_REAL"])
            )
