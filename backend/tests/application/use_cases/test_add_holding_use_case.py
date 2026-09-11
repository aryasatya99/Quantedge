"""
Unit Tests: AddHoldingUseCase

Fokus utama: memverifikasi logic average-in matematis benar ketika
user menambah holding untuk symbol yang sudah dimiliki sebelumnya.
Menggunakan FakeHoldingRepository -- TIDAK memerlukan PostgreSQL.
"""

import uuid
from decimal import Decimal

import pytest

from app.application.dto.portfolio_dto import AddHoldingInput
from app.application.use_cases.add_holding import AddHoldingUseCase
from app.domain.exceptions.domain_exceptions import InvalidQuantityError
from tests.fakes.fake_holding_repository import FakeHoldingRepository


@pytest.fixture
def repository() -> FakeHoldingRepository:
    return FakeHoldingRepository()


@pytest.fixture
def use_case(repository) -> AddHoldingUseCase:
    return AddHoldingUseCase(repository)


@pytest.fixture
def user_id() -> uuid.UUID:
    return uuid.uuid4()


class TestAddHoldingNewPosition:
    async def test_creates_new_holding_when_none_exists(self, use_case, user_id):
        result = await use_case.execute(AddHoldingInput(
            user_id=user_id, symbol="BINANCE:BTCUSDT",
            quantity=Decimal("0.5"), average_buy_price=Decimal("60000"),
        ))
        assert result.quantity == Decimal("0.5")
        assert result.average_buy_price == Decimal("60000")
        assert result.total_cost == Decimal("30000")


class TestAddHoldingAverageIn:
    async def test_averages_in_correctly_for_existing_position(self, use_case, user_id):
        """
        Test kasus paling penting: beli 0.5 BTC @ $60k, lalu beli 0.5 BTC
        lagi @ $70k -- hasil akhir HARUS 1.0 BTC @ $65k rata-rata (average).
        """
        await use_case.execute(AddHoldingInput(
            user_id=user_id, symbol="BINANCE:BTCUSDT",
            quantity=Decimal("0.5"), average_buy_price=Decimal("60000"),
        ))
        result = await use_case.execute(AddHoldingInput(
            user_id=user_id, symbol="BINANCE:BTCUSDT",
            quantity=Decimal("0.5"), average_buy_price=Decimal("70000"),
        ))

        assert result.quantity == Decimal("1.0")
        assert result.average_buy_price == Decimal("65000")
        assert result.total_cost == Decimal("65000")

    async def test_average_in_with_unequal_quantities(self, use_case, user_id):
        """
        Test average-in dengan kuantitas berbeda: 2 unit @ $100 (total $200),
        lalu 1 unit @ $400 (total $400) -- rata-rata harus (200+400)/3 = $200.
        """
        await use_case.execute(AddHoldingInput(
            user_id=user_id, symbol="AAPL",
            quantity=Decimal("2"), average_buy_price=Decimal("100"),
        ))
        result = await use_case.execute(AddHoldingInput(
            user_id=user_id, symbol="AAPL",
            quantity=Decimal("1"), average_buy_price=Decimal("400"),
        ))

        assert result.quantity == Decimal("3")
        assert result.average_buy_price == Decimal("200")

    async def test_different_symbols_do_not_average_together(self, use_case, user_id, repository):
        """Holding untuk symbol BERBEDA tidak boleh saling mempengaruhi average price."""
        await use_case.execute(AddHoldingInput(
            user_id=user_id, symbol="BINANCE:BTCUSDT",
            quantity=Decimal("1"), average_buy_price=Decimal("60000"),
        ))
        await use_case.execute(AddHoldingInput(
            user_id=user_id, symbol="BINANCE:ETHUSDT",
            quantity=Decimal("10"), average_buy_price=Decimal("3000"),
        ))

        all_holdings = await repository.find_all_by_user(user_id)
        assert len(all_holdings) == 2


class TestAddHoldingValidation:
    async def test_zero_quantity_raises_error(self, use_case, user_id):
        with pytest.raises(InvalidQuantityError):
            await use_case.execute(AddHoldingInput(
                user_id=user_id, symbol="AAPL",
                quantity=Decimal("0"), average_buy_price=Decimal("100"),
            ))

    async def test_negative_quantity_raises_error(self, use_case, user_id):
        with pytest.raises(InvalidQuantityError):
            await use_case.execute(AddHoldingInput(
                user_id=user_id, symbol="AAPL",
                quantity=Decimal("-5"), average_buy_price=Decimal("100"),
            ))
