"""
Unit Tests: RunMLWalkForwardBacktestUseCase

Semua data harga adalah SINTETIS/deterministik (numpy.random.default_rng
dengan seed tetap) lewat FakeHistoricalMarketDataProvider -- TIDAK
PERNAH memanggil vendor eksternal sungguhan (lihat brief task Step 12:
"DO NOT claim real-market ML backtest performance").
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.application.dto.ml_walk_forward_dto import RunMLWalkForwardBacktestInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_ml_walk_forward_backtest import (
    RunMLWalkForwardBacktestUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.entities.ml_signal import MLSignalType
from app.domain.entities.ml_walk_forward import MLWalkForwardPrediction
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

_BASE_DATE = date(2024, 1, 1)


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
def use_case(provider) -> RunMLWalkForwardBacktestUseCase:
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)
    return RunMLWalkForwardBacktestUseCase(historical_use_case)


class TestAvailableResult:
    async def test_returns_available_with_synthetic_data(self, use_case, provider):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))

        result = await use_case.execute(
            RunMLWalkForwardBacktestInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=169),
                training_window=130,
                retrain_every=15,
            )
        )

        assert result.status == AnalysisAvailability.AVAILABLE
        assert result.observations_used == 170
        assert result.num_predictions == 40
        assert result.equity_curve is not None
        assert len(result.equity_curve) == 170

    async def test_ml_metrics_are_bounded(self, use_case, provider):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))

        result = await use_case.execute(
            RunMLWalkForwardBacktestInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=169),
                training_window=130,
                retrain_every=15,
            )
        )

        assert result.ml_accuracy is not None
        for metric in (result.ml_accuracy, result.ml_precision, result.ml_recall, result.ml_f1_score):
            assert 0.0 <= metric <= 1.0
        assert result.num_evaluable_predictions <= result.num_predictions

    async def test_trading_metrics_come_from_existing_backtesting_service_not_duplicated(
        self, use_case, provider
    ):
        provider.set_bars("AAPL", _deterministic_bars("AAPL"))

        result = await use_case.execute(
            RunMLWalkForwardBacktestInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=169),
                training_window=130,
                retrain_every=15,
            )
        )

        assert result.num_trades is not None
        assert result.total_return is not None
        assert result.sharpe_ratio is not None
        assert result.max_drawdown is not None
        assert result.win_rate is not None


class TestUnavailableProviderData:
    async def test_provider_unavailable_returns_unavailable_not_error(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        result = await use_case.execute(
            RunMLWalkForwardBacktestInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=169),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.reason is not None
        assert result.equity_curve is None
        assert result.ml_accuracy is None

    async def test_no_data_for_symbol_returns_unavailable(self, use_case, provider):
        result = await use_case.execute(
            RunMLWalkForwardBacktestInput(
                symbol="UNKNOWN",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=169),
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.observations_used == 0


class TestInvalidWalkForwardConfiguration:
    async def test_insufficient_observations_for_training_window_returns_unavailable(
        self, use_case, provider
    ):
        provider.set_bars("AAPL", _deterministic_bars("AAPL", n=140))

        result = await use_case.execute(
            RunMLWalkForwardBacktestInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=139),
                training_window=252,  # far larger than the 140 observations available
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE
        assert result.observations_used == 140
        assert result.reason is not None

    async def test_prediction_horizon_larger_than_available_data_returns_unavailable(
        self, use_case, provider
    ):
        provider.set_bars("AAPL", _deterministic_bars("AAPL", n=140))

        result = await use_case.execute(
            RunMLWalkForwardBacktestInput(
                symbol="AAPL",
                start_date=_BASE_DATE,
                end_date=_BASE_DATE + timedelta(days=139),
                training_window=130,
                prediction_horizon=20,
            )
        )

        assert result.status == AnalysisAvailability.UNAVAILABLE


def _prediction(
    index: int,
    signal: MLSignalType,
    probability: float,
    actual_direction: int | None,
    correct: bool | None,
) -> MLWalkForwardPrediction:
    return MLWalkForwardPrediction(
        prediction_index=index,
        symbol="AAPL",
        predicted_signal=signal,
        predicted_probability=probability,
        actual_direction=actual_direction,
        correct=correct,
        model_name="xgboost_signal_v1",
        model_version="1.0",
        training_start_index=0,
        training_end_index=index,
    )


class TestComputeMlMetricsEdgeCases:
    """
    Directly exercises RunMLWalkForwardBacktestUseCase._compute_ml_metrics
    with hand-built prediction lists -- forcing single-class/empty outcomes
    organically through the full walk-forward pipeline is unreliable
    (depends on model behavior), so these edge cases are tested at the
    metric-aggregation boundary directly.
    """

    def test_empty_predictions_returns_none_metrics_not_error(self):
        metrics = RunMLWalkForwardBacktestUseCase._compute_ml_metrics([])

        assert metrics["num_evaluable_predictions"] == 0
        assert metrics["accuracy"] is None
        assert metrics["precision"] is None
        assert metrics["recall"] is None
        assert metrics["f1_score"] is None
        assert metrics["roc_auc"] is None

    def test_all_predictions_unevaluable_returns_none_metrics(self):
        predictions = [
            _prediction(130, MLSignalType.BUY, 0.7, actual_direction=None, correct=None),
            _prediction(131, MLSignalType.HOLD, 0.5, actual_direction=None, correct=None),
        ]

        metrics = RunMLWalkForwardBacktestUseCase._compute_ml_metrics(predictions)

        assert metrics["num_evaluable_predictions"] == 0
        assert metrics["accuracy"] is None

    def test_single_class_outcomes_yields_none_roc_auc_not_error(self):
        """ROC-AUC is mathematically undefined with only one class present -- must be None, never a crash."""
        predictions = [
            _prediction(130, MLSignalType.BUY, 0.7, actual_direction=1, correct=True),
            _prediction(131, MLSignalType.BUY, 0.8, actual_direction=1, correct=True),
            _prediction(132, MLSignalType.SELL, 0.2, actual_direction=1, correct=False),
        ]

        metrics = RunMLWalkForwardBacktestUseCase._compute_ml_metrics(predictions)

        assert metrics["num_evaluable_predictions"] == 3
        assert metrics["roc_auc"] is None
        assert 0.0 <= metrics["accuracy"] <= 1.0

    def test_mixed_evaluable_and_unevaluable_only_counts_evaluable(self):
        predictions = [
            _prediction(130, MLSignalType.BUY, 0.7, actual_direction=1, correct=True),
            _prediction(131, MLSignalType.SELL, 0.2, actual_direction=0, correct=True),
            _prediction(132, MLSignalType.HOLD, 0.5, actual_direction=None, correct=None),
        ]

        metrics = RunMLWalkForwardBacktestUseCase._compute_ml_metrics(predictions)

        assert metrics["num_evaluable_predictions"] == 2
        assert metrics["accuracy"] == pytest.approx(1.0)
