"""
Unit Tests: BacktestStrategyFromHistoricalDataUseCase
"""

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.application.dto.backtest_dto import RunBacktestOutput
from app.application.dto.strategy_dto import (
    BacktestStrategyFromHistoricalDataInput,
    SaveStrategyInput,
)
from app.application.use_cases.backtest_strategy_from_historical_data import (
    BacktestStrategyFromHistoricalDataUseCase,
)
from app.application.use_cases.create_strategy import CreateStrategyUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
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
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.exceptions.domain_exceptions import (
    StrategyNotFoundError,
    UnauthorizedStrategyAccessError,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability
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


def _sma_cross_group(short=5, long=20) -> ConditionGroup:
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


@pytest.fixture
def strategy_repository() -> FakeStrategyRepository:
    return FakeStrategyRepository()


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def use_case(strategy_repository, provider) -> BacktestStrategyFromHistoricalDataUseCase:
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    return BacktestStrategyFromHistoricalDataUseCase(strategy_repository, historical_use_case)


async def _create_strategy(strategy_repository, user_id=USER_A, short=5, long=20):
    return await CreateStrategyUseCase(strategy_repository).execute(
        SaveStrategyInput(
            user_id=user_id,
            name="Golden Cross",
            description="",
            symbol="AAPL",
            timeframe=None,
            entry_rule=_sma_cross_group(short, long),
            exit_rule=_sma_cross_group(long, short),
            position_sizing=PositionSizing(type=PositionSizingType.PERCENT_OF_CAPITAL, value=10),
        )
    )


class TestSuccessfulHistoricalBacktest:
    async def test_available_with_sufficient_data(self, use_case, strategy_repository, provider):
        strategy = await _create_strategy(strategy_repository)
        prices = [100.0 + i * 0.5 for i in range(100)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 10),
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert isinstance(result.result, RunBacktestOutput)
        assert len(result.result.equity_curve) == 100
        assert result.observations_used == 100

    async def test_uses_existing_backtesting_service_output_shape(
        self, use_case, strategy_repository, provider
    ):
        strategy = await _create_strategy(strategy_repository)
        prices = [100.0 + i * 0.5 for i in range(100)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 10),
            )
        )

        for field_name in (
            "total_return",
            "annualized_return",
            "annualized_volatility",
            "sharpe_ratio",
            "max_drawdown",
            "num_trades",
            "win_rate",
            "equity_curve",
        ):
            assert hasattr(result.result, field_name)


class TestOwnership:
    async def test_strategy_not_found_raises(self, use_case):
        with pytest.raises(StrategyNotFoundError):
            await use_case.execute(
                BacktestStrategyFromHistoricalDataInput(
                    strategy_id=uuid.uuid4(),
                    user_id=USER_A,
                    symbol="AAPL",
                    start_date=date(2026, 1, 1),
                    end_date=date(2026, 4, 10),
                )
            )

    async def test_non_owner_cannot_backtest(self, use_case, strategy_repository):
        strategy = await _create_strategy(strategy_repository, user_id=USER_A)

        with pytest.raises(UnauthorizedStrategyAccessError):
            await use_case.execute(
                BacktestStrategyFromHistoricalDataInput(
                    strategy_id=strategy.id,
                    user_id=USER_B,
                    symbol="AAPL",
                    start_date=date(2026, 1, 1),
                    end_date=date(2026, 4, 10),
                )
            )


class TestUnavailableDataHandling:
    async def test_invalid_symbol_returns_unavailable(self, use_case, strategy_repository):
        strategy = await _create_strategy(strategy_repository)

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 10),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.result is None

    async def test_invalid_date_range_returns_unavailable(self, use_case, strategy_repository):
        strategy = await _create_strategy(strategy_repository)

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=date(2026, 4, 10),
                end_date=date(2026, 1, 1),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE

    async def test_provider_unavailable_returns_unavailable(
        self, use_case, strategy_repository, provider
    ):
        strategy = await _create_strategy(strategy_repository)
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 10),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.reason is not None

    async def test_insufficient_observations_returns_unavailable(
        self, use_case, strategy_repository, provider
    ):
        strategy = await _create_strategy(strategy_repository)
        # Hanya 10 bar -- di bawah baseline minimum 60.
        provider.set_bars("AAPL", [_bar("AAPL", i, 100.0 + i) for i in range(10)])

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 10),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.observations_used == 10
        assert "60" in result.reason or "required" in result.reason.lower()

    async def test_lookback_requirement_scales_with_largest_indicator_period(
        self, use_case, strategy_repository, provider
    ):
        """Strategi dengan SMA(200) butuh > 60 observasi (baseline) -- min = period + buffer."""
        strategy = await _create_strategy(strategy_repository, short=20, long=200)
        # 90 bar: lolos baseline 60, tapi TIDAK cukup untuk SMA(200)+buffer(10) = 210.
        provider.set_bars("AAPL", [_bar("AAPL", i, 100.0 + i * 0.1) for i in range(90)])

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert "200" in result.reason


class TestHistoricalBenchmarkComparison:
    async def test_benchmark_symbol_success_populates_comparison(
        self, use_case, strategy_repository, provider
    ):
        strategy = await _create_strategy(strategy_repository)
        prices = [100.0 + i * 0.5 for i in range(100)]
        benchmark_prices = [50.0 + i * 0.2 for i in range(100)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        provider.set_bars("SPY", [_bar("SPY", i, p) for i, p in enumerate(benchmark_prices)])

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 10),
                benchmark_symbol="SPY",
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result.benchmark_return is not None
        assert result.result.alpha is not None
        assert result.result.beta is not None
        # The benchmark fetch must have gone through the SAME provider
        # instance (no bypass) -- 2 calls total: asset + benchmark.
        assert provider.call_count == 2

    async def test_no_benchmark_symbol_leaves_fields_none_and_result_unaffected(
        self, use_case, strategy_repository, provider
    ):
        strategy = await _create_strategy(strategy_repository)
        prices = [100.0 + i * 0.5 for i in range(100)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 10),
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result.benchmark_return is None
        assert result.result.alpha is None
        assert result.result.beta is None
        assert provider.call_count == 1  # only the asset -- no benchmark fetch attempted

    async def test_unresolvable_benchmark_does_not_fail_the_primary_backtest(
        self, use_case, strategy_repository, provider
    ):
        strategy = await _create_strategy(strategy_repository)
        prices = [100.0 + i * 0.5 for i in range(100)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        provider.mark_unavailable("NOSUCHTICKER")

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 4, 10),
                benchmark_symbol="NOSUCHTICKER",
            )
        )

        # Primary backtest still succeeds -- benchmark is additive, never
        # a precondition for an otherwise-valid result.
        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result is not None
        assert len(result.result.equity_curve) == 100
        # No fabrication: benchmark fields stay None, not a fake number.
        assert result.result.benchmark_return is None
        assert result.result.alpha is None
        assert result.result.beta is None

    async def test_insufficient_overlapping_dates_leaves_benchmark_fields_none(
        self, use_case, strategy_repository, provider
    ):
        strategy = await _create_strategy(strategy_repository)
        # Strategy bars on EVEN day-offsets, benchmark bars on ODD
        # day-offsets -- both sets fall inside the SAME queried date
        # range (so the provider fetch itself succeeds, non-empty), but
        # the two symbols share ZERO exact dates, so ReturnSeriesService.align
        # must produce an empty intersection.
        prices = [100.0 + i * 0.5 for i in range(100)]
        provider.set_bars(
            "AAPL", [_bar("AAPL", i * 2, p) for i, p in enumerate(prices)]
        )
        provider.set_bars(
            "SPY", [_bar("SPY", i * 2 + 1, 50.0 + i * 0.2) for i in range(100)]
        )

        result = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(
                strategy_id=strategy.id,
                user_id=USER_A,
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
                benchmark_symbol="SPY",
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.result.benchmark_return is None
        assert result.result.alpha is None
        assert result.result.beta is None


class TestHistoricalBacktestSlippage:
    """POST /strategies/{id}/backtest/historical -- optional slippage_pct, same mechanism as raw flows."""

    async def test_default_slippage_matches_omitted(self, use_case, strategy_repository, provider):
        strategy = await _create_strategy(strategy_repository)
        prices = [100.0 + i * 0.5 for i in range(100)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        common = dict(
            strategy_id=strategy.id,
            user_id=USER_A,
            symbol="AAPL",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 4, 10),
        )
        omitted = await use_case.execute(BacktestStrategyFromHistoricalDataInput(**common))
        explicit_zero = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(**common, slippage_pct=0.0)
        )

        assert omitted.result == explicit_zero.result

    async def test_slippage_reduces_total_return_for_a_trading_strategy(
        self, strategy_repository, provider
    ):
        strategy = await _create_strategy(strategy_repository, short=5, long=20)
        # Oscillating prices to force multiple crossovers.
        prices = [100 + 10 * ((-1) ** (i // 5)) + i * 0.1 for i in range(150)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        historical_repository = FakeHistoricalPriceRepository()
        historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
        use_case = BacktestStrategyFromHistoricalDataUseCase(strategy_repository, historical_use_case)

        common = dict(
            strategy_id=strategy.id,
            user_id=USER_A,
            symbol="AAPL",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 1) + timedelta(days=149),
        )
        no_slippage = await use_case.execute(BacktestStrategyFromHistoricalDataInput(**common))
        with_slippage = await use_case.execute(
            BacktestStrategyFromHistoricalDataInput(**common, slippage_pct=0.02)
        )

        assert no_slippage.status == AnalysisAvailability.AVAILABLE
        assert with_slippage.status == AnalysisAvailability.AVAILABLE
        if no_slippage.result.num_trades > 0:
            assert with_slippage.result.total_return <= no_slippage.result.total_return
        assert with_slippage.result.num_trades == no_slippage.result.num_trades
