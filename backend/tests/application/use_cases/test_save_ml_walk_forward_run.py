"""
Unit Tests: SaveMLWalkForwardRunUseCase

Semua data harga adalah SINTETIS/deterministik lewat
FakeHistoricalMarketDataProvider + FakeMLWalkForwardRunRepository --
TIDAK PERNAH memanggil vendor eksternal atau PostgreSQL sungguhan.
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.application.dto.ml_walk_forward_run_dto import SaveMLWalkForwardRunInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_ml_walk_forward_backtest import (
    RunMLWalkForwardBacktestUseCase,
)
from app.application.use_cases.save_ml_walk_forward_run import SaveMLWalkForwardRunUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_ml_walk_forward_run_repository import FakeMLWalkForwardRunRepository

import uuid

_BASE_DATE = date(2024, 1, 1)
USER_A = uuid.uuid4()
USER_B = uuid.uuid4()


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


def _deterministic_bars(symbol: str, n=170, seed=5) -> list[HistoricalPriceBar]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.5), 1.0))
    return [_bar(symbol, i, p) for i, p in enumerate(prices)]


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def run_repository() -> FakeMLWalkForwardRunRepository:
    return FakeMLWalkForwardRunRepository()


@pytest.fixture
def use_case(provider, run_repository) -> SaveMLWalkForwardRunUseCase:
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    backtest_use_case = RunMLWalkForwardBacktestUseCase(historical_use_case)
    return SaveMLWalkForwardRunUseCase(backtest_use_case, run_repository)


class TestSaveMLWalkForwardRunUseCase:
    async def test_saves_available_run_and_returns_it_with_an_id(
        self, use_case, provider, run_repository
    ):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))

        result = await use_case.execute(
            SaveMLWalkForwardRunInput(
                user_id=USER_A,
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=169),
                training_window=130,
                retrain_every=15,
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.id is not None
        stored = await run_repository.find_by_id(result.id)
        assert stored is not None
        assert stored.user_id == USER_A

    async def test_saves_unavailable_run_with_reason_not_discarded(
        self, use_case, provider, run_repository
    ):
        """Runs must be saved even when the underlying backtest reports UNAVAILABLE -- the user's history includes failed attempts."""
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            SaveMLWalkForwardRunInput(
                user_id=USER_A,
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=169),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.reason is not None
        stored = await run_repository.find_by_id(result.id)
        assert stored is not None
        assert stored.reason == result.reason

    async def test_saved_run_does_not_contain_the_fitted_model_or_pickled_object(
        self, use_case, provider, run_repository
    ):
        """The stored run must be pure data (numbers/strings/lists) -- no opaque model object."""
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))

        result = await use_case.execute(
            SaveMLWalkForwardRunInput(
                user_id=USER_A,
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=169),
                training_window=130,
                retrain_every=15,
            )
        )

        stored = await run_repository.find_by_id(result.id)
        for field_value in vars(stored).values():
            assert not hasattr(field_value, "predict_proba")  # not an sklearn/xgboost model

    async def test_runs_are_isolated_per_user(self, use_case, provider, run_repository):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))

        result_a = await use_case.execute(
            SaveMLWalkForwardRunInput(
                user_id=USER_A,
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=169),
                training_window=130,
                retrain_every=15,
            )
        )
        result_b = await use_case.execute(
            SaveMLWalkForwardRunInput(
                user_id=USER_B,
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=169),
                training_window=130,
                retrain_every=15,
            )
        )

        runs_a = await run_repository.find_all_by_user(USER_A)
        runs_b = await run_repository.find_all_by_user(USER_B)
        assert [r.id for r in runs_a] == [result_a.id]
        assert [r.id for r in runs_b] == [result_b.id]
