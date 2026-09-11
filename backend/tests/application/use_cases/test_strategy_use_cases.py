"""
Unit Tests: Strategy Builder Use Cases (Create/Update/Delete/Get/List/Backtest)
"""

import uuid

import pytest

from app.application.dto.backtest_dto import RunBacktestOutput
from app.application.dto.strategy_dto import BacktestStrategyInput, SaveStrategyInput
from app.application.use_cases.backtest_strategy import BacktestStrategyUseCase
from app.application.use_cases.create_strategy import CreateStrategyUseCase
from app.application.use_cases.delete_strategy import DeleteStrategyUseCase
from app.application.use_cases.get_strategy import GetStrategyUseCase, ListStrategiesUseCase
from app.application.use_cases.update_strategy import UpdateStrategyInput, UpdateStrategyUseCase
from app.domain.entities.strategy_definition import (
    ComparisonOperator,
    Condition,
    ConditionGroup,
    IndicatorType,
    LogicalOperator,
    Operand,
    OperandType,
    PositionSizing,
    PositionSizingType,
)
from app.domain.exceptions.domain_exceptions import (
    StrategyNotFoundError,
    StrategyValidationError,
    UnauthorizedStrategyAccessError,
)
from tests.fakes.fake_strategy_repository import FakeStrategyRepository

USER_A = uuid.uuid4()
USER_B = uuid.uuid4()


def _sma_cross_group(short=20, long=50) -> ConditionGroup:
    return ConditionGroup(
        operator=LogicalOperator.AND,
        conditions=[
            Condition(
                left=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=short),
                operator=ComparisonOperator.GREATER_THAN,
                right=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=long),
            )
        ],
    )


def _save_input(user_id=USER_A, name="Golden Cross") -> SaveStrategyInput:
    return SaveStrategyInput(
        user_id=user_id,
        name=name,
        description="Classic golden cross strategy",
        symbol="AAPL",
        timeframe="1D",
        entry_rule=_sma_cross_group(20, 50),
        exit_rule=_sma_cross_group(50, 20),
        position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
    )


@pytest.fixture
def repository() -> FakeStrategyRepository:
    return FakeStrategyRepository()


class TestCreateStrategy:
    async def test_creates_strategy_with_valid_definition(self, repository):
        use_case = CreateStrategyUseCase(repository)

        result = await use_case.execute(_save_input())

        assert result.name == "Golden Cross"
        assert result.condition_count == 2

    async def test_rejects_invalid_definition(self, repository):
        use_case = CreateStrategyUseCase(repository)
        invalid_input = _save_input(name="")

        with pytest.raises(StrategyValidationError):
            await use_case.execute(invalid_input)

    async def test_created_strategy_is_persisted(self, repository):
        use_case = CreateStrategyUseCase(repository)

        result = await use_case.execute(_save_input())

        stored = await repository.find_by_id(result.id)
        assert stored is not None
        assert stored.user_id == USER_A


class TestGetStrategy:
    async def test_owner_can_retrieve_strategy(self, repository):
        created = await CreateStrategyUseCase(repository).execute(_save_input(user_id=USER_A))

        result = await GetStrategyUseCase(repository).execute(created.id, USER_A)

        assert result.id == created.id

    async def test_non_owner_cannot_retrieve_strategy(self, repository):
        created = await CreateStrategyUseCase(repository).execute(_save_input(user_id=USER_A))

        with pytest.raises(UnauthorizedStrategyAccessError):
            await GetStrategyUseCase(repository).execute(created.id, USER_B)

    async def test_nonexistent_strategy_raises_not_found(self, repository):
        with pytest.raises(StrategyNotFoundError):
            await GetStrategyUseCase(repository).execute(uuid.uuid4(), USER_A)


class TestListStrategies:
    async def test_lists_only_own_strategies(self, repository):
        await CreateStrategyUseCase(repository).execute(_save_input(user_id=USER_A, name="A1"))
        await CreateStrategyUseCase(repository).execute(_save_input(user_id=USER_B, name="B1"))

        result = await ListStrategiesUseCase(repository).execute(USER_A)

        assert [s.name for s in result] == ["A1"]

    async def test_empty_list_for_user_with_no_strategies(self, repository):
        result = await ListStrategiesUseCase(repository).execute(USER_A)

        assert result == []


class TestUpdateStrategy:
    async def test_owner_can_update_strategy(self, repository):
        created = await CreateStrategyUseCase(repository).execute(_save_input(user_id=USER_A))

        result = await UpdateStrategyUseCase(repository).execute(
            UpdateStrategyInput(
                strategy_id=created.id,
                user_id=USER_A,
                name="Updated Name",
                description="updated",
                symbol="MSFT",
                timeframe="1H",
                entry_rule=_sma_cross_group(10, 30),
                exit_rule=_sma_cross_group(30, 10),
                position_sizing=PositionSizing(type=PositionSizingType.FIXED_QUANTITY, value=100),
            )
        )

        assert result.name == "Updated Name"
        assert result.symbol == "MSFT"

    async def test_non_owner_cannot_update_strategy(self, repository):
        created = await CreateStrategyUseCase(repository).execute(_save_input(user_id=USER_A))

        with pytest.raises(UnauthorizedStrategyAccessError):
            await UpdateStrategyUseCase(repository).execute(
                UpdateStrategyInput(
                    strategy_id=created.id,
                    user_id=USER_B,
                    name="Hacked",
                    description="",
                    symbol=None,
                    timeframe=None,
                    entry_rule=_sma_cross_group(),
                    exit_rule=_sma_cross_group(50, 20),
                    position_sizing=PositionSizing(
                        type=PositionSizingType.PERCENT_OF_CAPITAL, value=10
                    ),
                )
            )

    async def test_update_rejects_invalid_definition(self, repository):
        created = await CreateStrategyUseCase(repository).execute(_save_input(user_id=USER_A))

        with pytest.raises(StrategyValidationError):
            await UpdateStrategyUseCase(repository).execute(
                UpdateStrategyInput(
                    strategy_id=created.id,
                    user_id=USER_A,
                    name="",
                    description="",
                    symbol=None,
                    timeframe=None,
                    entry_rule=_sma_cross_group(),
                    exit_rule=_sma_cross_group(50, 20),
                    position_sizing=PositionSizing(
                        type=PositionSizingType.PERCENT_OF_CAPITAL, value=10
                    ),
                )
            )

    async def test_updating_nonexistent_strategy_raises_not_found(self, repository):
        with pytest.raises(StrategyNotFoundError):
            await UpdateStrategyUseCase(repository).execute(
                UpdateStrategyInput(
                    strategy_id=uuid.uuid4(),
                    user_id=USER_A,
                    name="X",
                    description="",
                    symbol=None,
                    timeframe=None,
                    entry_rule=_sma_cross_group(),
                    exit_rule=_sma_cross_group(50, 20),
                    position_sizing=PositionSizing(
                        type=PositionSizingType.PERCENT_OF_CAPITAL, value=10
                    ),
                )
            )


class TestDeleteStrategy:
    async def test_owner_can_delete_strategy(self, repository):
        created = await CreateStrategyUseCase(repository).execute(_save_input(user_id=USER_A))

        await DeleteStrategyUseCase(repository).execute(created.id, USER_A)

        assert await repository.find_by_id(created.id) is None

    async def test_non_owner_cannot_delete_strategy(self, repository):
        created = await CreateStrategyUseCase(repository).execute(_save_input(user_id=USER_A))

        with pytest.raises(UnauthorizedStrategyAccessError):
            await DeleteStrategyUseCase(repository).execute(created.id, USER_B)

        assert await repository.find_by_id(created.id) is not None

    async def test_deleting_nonexistent_strategy_raises_not_found(self, repository):
        with pytest.raises(StrategyNotFoundError):
            await DeleteStrategyUseCase(repository).execute(uuid.uuid4(), USER_A)


class TestBacktestStrategyIntegration:
    """
    Membuktikan integrasi StrategyDefinition -> StrategyAdapter ->
    BacktestingService yang SUDAH ADA (tidak ada engine baru) --
    memakai data harga deterministik (bukan live market data).
    """

    async def test_backtest_uses_existing_backtesting_engine(self, repository):
        trending_prices = [100.0 + i * 0.5 for i in range(100)]
        created = await CreateStrategyUseCase(repository).execute(
            SaveStrategyInput(
                user_id=USER_A,
                name="Trend Follower",
                description="",
                symbol=None,
                timeframe=None,
                entry_rule=_sma_cross_group(5, 20),
                exit_rule=_sma_cross_group(20, 5),
                position_sizing=PositionSizing(
                    type=PositionSizingType.PERCENT_OF_CAPITAL, value=100
                ),
            )
        )

        result = await BacktestStrategyUseCase(repository).execute(
            BacktestStrategyInput(
                strategy_id=created.id,
                user_id=USER_A,
                prices=trending_prices,
                initial_capital=10_000.0,
                transaction_cost_pct=0.0,
            )
        )

        assert isinstance(result, RunBacktestOutput)
        assert len(result.equity_curve) == len(trending_prices)
        # Uptrend monoton + golden cross -> strategi masuk posisi -> return positif.
        assert result.total_return > 0

    async def test_non_owner_cannot_backtest_strategy(self, repository):
        created = await CreateStrategyUseCase(repository).execute(_save_input(user_id=USER_A))

        with pytest.raises(UnauthorizedStrategyAccessError):
            await BacktestStrategyUseCase(repository).execute(
                BacktestStrategyInput(
                    strategy_id=created.id,
                    user_id=USER_B,
                    prices=[100.0 + i for i in range(70)],
                    initial_capital=10_000.0,
                    transaction_cost_pct=0.0,
                )
            )

    async def test_backtesting_nonexistent_strategy_raises_not_found(self, repository):
        with pytest.raises(StrategyNotFoundError):
            await BacktestStrategyUseCase(repository).execute(
                BacktestStrategyInput(
                    strategy_id=uuid.uuid4(),
                    user_id=USER_A,
                    prices=[100.0 + i for i in range(70)],
                    initial_capital=10_000.0,
                    transaction_cost_pct=0.0,
                )
            )
