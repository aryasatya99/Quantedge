"""
Unit Tests: BacktestStrategyFromHistoricalDataUseCase -- ML_SIGNAL/ML_PROBABILITY integration

Proves the ML-aware strategy backtest flow end-to-end with FAKE/
deterministic infra only (no live vendor, no live model persistence):

    StrategyDefinition (ML operands)
        -> GenerateMLSignalUseCase (existing ML Signal Engine, unmodified)
        -> MLStrategyContext
        -> DynamicStrategy
        -> BacktestingService (existing, unmodified) <- THE point being proven
"""

import uuid
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.application.dto.ml_signal_dto import TrainMLModelInput
from app.application.dto.strategy_dto import (
    BacktestStrategyFromHistoricalDataInput,
    SaveStrategyInput,
)
from app.application.use_cases.backtest_strategy_from_historical_data import (
    BacktestStrategyFromHistoricalDataUseCase,
)
from app.application.use_cases.create_strategy import CreateStrategyUseCase
from app.application.use_cases.generate_ml_signal import GenerateMLSignalUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.train_ml_model import TrainMLModelUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.entities.ml_signal import MLSignalType
from app.domain.entities.strategy_definition import (
    ComparisonOperator,
    Condition,
    ConditionGroup,
    LogicalOperator,
    Operand,
    OperandType,
    PositionSizing,
    PositionSizingType,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.ml.in_memory_ml_model_repository import InMemoryMLModelRepository
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_strategy_repository import FakeStrategyRepository

USER_A = uuid.uuid4()
USER_B = uuid.uuid4()
_BASE_DATE = date(2026, 1, 1)


def _bar(symbol: str, day_offset: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=_BASE_DATE + timedelta(days=day_offset),
        interval=PriceInterval.DAILY,
        open=Decimal(str(close)),
        high=Decimal(str(close)),
        low=Decimal(str(close)),
        close=Decimal(str(close)),
        adjusted_close=Decimal(str(close)),
        volume=1000,
    )


def _deterministic_prices(n=250, seed=13) -> list[float]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.5), 1.0))
    return prices


def _ml_probability_strategy_group(threshold=0.5) -> ConditionGroup:
    return ConditionGroup(
        operator=LogicalOperator.AND,
        conditions=[
            Condition(
                left=Operand(type=OperandType.ML_PROBABILITY),
                operator=ComparisonOperator.GREATER_THAN,
                right=Operand(type=OperandType.CONSTANT, constant_value=threshold),
            )
        ],
    )


def _ml_signal_strategy_group(signal=MLSignalType.BUY) -> ConditionGroup:
    return ConditionGroup(
        operator=LogicalOperator.AND,
        conditions=[
            Condition(
                left=Operand(type=OperandType.ML_SIGNAL),
                operator=ComparisonOperator.EQUAL,
                right=Operand(type=OperandType.ML_SIGNAL_LITERAL, ml_signal_literal=signal),
            )
        ],
    )


@pytest.fixture
def strategy_repository() -> FakeStrategyRepository:
    return FakeStrategyRepository()


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def ml_model_repository() -> InMemoryMLModelRepository:
    return InMemoryMLModelRepository()


@pytest.fixture
def use_case(strategy_repository, provider, ml_model_repository) -> BacktestStrategyFromHistoricalDataUseCase:
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    generate_ml_signal_use_case = GenerateMLSignalUseCase(ml_model_repository)
    return BacktestStrategyFromHistoricalDataUseCase(
        strategy_repository, historical_use_case, generate_ml_signal_use_case
    )


async def _create_strategy(strategy_repository, entry_group, exit_group=None, user_id=USER_A):
    return await CreateStrategyUseCase(strategy_repository).execute(
        SaveStrategyInput(
            user_id=user_id,
            name="ML Strategy",
            description="",
            symbol="AAPL",
            timeframe=None,
            entry_rule=entry_group,
            exit_rule=exit_group or entry_group,
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        )
    )


class TestMLStrategyWithTrainedModel:
    async def test_ml_probability_strategy_is_available_and_uses_backtesting_service(
        self, use_case, strategy_repository, provider, ml_model_repository
    ):
        prices = _deterministic_prices()
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        # Model trained on the SAME symbol/prices before the strategy is backtested --
        # never trained implicitly during evaluation (see GenerateMLSignalUseCase reuse).
        await TrainMLModelUseCase(ml_model_repository).execute(
            TrainMLModelInput(symbol="AAPL", prices=prices)
        )
        strategy = await _create_strategy(strategy_repository, _ml_probability_strategy_group(0.0))

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=len(prices) - 1),
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        # Proves BacktestingService actually ran (equity curve length == bars used, not fabricated).
        assert len(result.result.equity_curve) == result.observations_used

    async def test_ml_signal_strategy_is_available(
        self, use_case, strategy_repository, provider, ml_model_repository
    ):
        prices = _deterministic_prices()
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        await TrainMLModelUseCase(ml_model_repository).execute(
            TrainMLModelInput(symbol="AAPL", prices=prices)
        )
        strategy = await _create_strategy(strategy_repository, _ml_signal_strategy_group())

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=len(prices) - 1),
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE

    async def test_no_ml_operands_never_touches_ml_signal_engine(
        self, use_case, strategy_repository, provider
    ):
        """A strategy with zero ML operands must succeed even with NO model ever trained."""
        prices = _deterministic_prices(n=100)
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        from app.domain.entities.strategy_definition import IndicatorType

        indicator_group = ConditionGroup(
            operator=LogicalOperator.AND,
            conditions=[
                Condition(
                    left=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=5),
                    operator=ComparisonOperator.GREATER_THAN,
                    right=Operand(type=OperandType.INDICATOR, indicator=IndicatorType.SMA, period=20),
                )
            ],
        )
        strategy = await _create_strategy(strategy_repository, indicator_group)

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=99),
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE


class TestMLStrategyWithoutTrainedModel:
    async def test_returns_unavailable_not_error_when_no_model_trained(
        self, use_case, strategy_repository, provider
    ):
        """No fabricated result: never silently trains a model, never fabricates a signal."""
        prices = _deterministic_prices()
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        strategy = await _create_strategy(strategy_repository, _ml_probability_strategy_group())

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=len(prices) - 1),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None
        assert result.reason is not None

    async def test_returns_unavailable_when_ml_signal_engine_not_configured(
        self, strategy_repository, provider
    ):
        historical_repository = FakeHistoricalPriceRepository()
        historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
        use_case_without_ml = BacktestStrategyFromHistoricalDataUseCase(
            strategy_repository, historical_use_case
        )  # generate_ml_signal_use_case omitted entirely (defaults to None)

        prices = _deterministic_prices()
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        strategy = await _create_strategy(strategy_repository, _ml_probability_strategy_group())

        result = await use_case_without_ml.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=len(prices) - 1),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None

    async def test_unavailable_historical_data_still_propagates_honestly(
        self, use_case, strategy_repository, provider
    ):
        provider.mark_unavailable("AAPL")
        strategy = await _create_strategy(strategy_repository, _ml_probability_strategy_group())

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=99),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.reason is not None


class TestStrategyOwnershipStillEnforcedForMLStrategies:
    async def test_non_owner_cannot_backtest_another_users_ml_strategy(
        self, use_case, strategy_repository, provider, ml_model_repository
    ):
        prices = _deterministic_prices()
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        await TrainMLModelUseCase(ml_model_repository).execute(
            TrainMLModelInput(symbol="AAPL", prices=prices)
        )
        strategy = await _create_strategy(
            strategy_repository, _ml_probability_strategy_group(), user_id=USER_A
        )

        from app.domain.exceptions.domain_exceptions import UnauthorizedStrategyAccessError

        with pytest.raises(UnauthorizedStrategyAccessError):
            await use_case.execute(
                BacktestStrategyFromHistoricalDataInput(
                    strategy_id=strategy.id,
                    user_id=USER_B,
                    symbol="AAPL",
                    start_date=_BASE_DATE,
                    end_date=_BASE_DATE + timedelta(days=len(prices) - 1),
                )
            )
