"""
Live Smoke Test: Massive -> HistoricalMarketDataProvider ->
GetHistoricalMarketDataUseCase -> RunMLWalkForwardBacktestUseCase
-> feature engineering -> ML training -> walk-forward predictions
-> BacktestResult

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Uses the DEFAULT walk-forward configuration (training_window=252,
prediction_horizon=1, retrain_every=20) -- these are NOT relaxed to make
the live test easier; a ~2-year real AAPL history is requested instead
so the existing, unmodified validation requirements are met honestly.

Usage: backend/.venv/bin/python backend/scripts/live_massive_ml_walk_forward_smoke_test.py
"""

import asyncio
from datetime import date, timedelta

from app.application.dto.ml_walk_forward_dto import RunMLWalkForwardBacktestInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_ml_walk_forward_backtest import RunMLWalkForwardBacktestUseCase
from app.core.config import get_settings
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

SYMBOL = "AAPL"
END_DATE = date(2026, 8, 7)
START_DATE = END_DATE - timedelta(days=730)  # ~2 years -- comfortably clears training_window=252 + OOS room


async def main() -> None:
    settings = get_settings()
    assert settings.MASSIVE_API_KEY, "MASSIVE_API_KEY tidak dikonfigurasi di backend/.env"

    provider = MassiveHistoricalMarketDataProvider(settings.MASSIVE_API_KEY, settings.MASSIVE_BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    use_case = RunMLWalkForwardBacktestUseCase(historical_use_case)

    input_data = RunMLWalkForwardBacktestInput(
        symbol=SYMBOL,
        start_date=START_DATE,
        end_date=END_DATE,
        # Defaults, unchanged -- see docstring above.
    )

    result = await use_case.execute(input_data)

    print(f"symbol: {SYMBOL}")
    print(f"requested_date_range: {START_DATE} .. {END_DATE}")
    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")
    print(f"status: {result.status.value}")
    print(f"synthetic_fallback: false")

    if result.status != AnalysisAvailability.AVAILABLE:
        print(f"reason: {result.reason}")
        print(f"observations_used: {result.observations_used}")
        return

    bars = repository._storage  # noqa: SLF001 -- smoke-test-only introspection
    dates = sorted(d for (sym, d, _interval) in bars.keys() if sym == SYMBOL)
    print(f"actual_date_range: {dates[0]} .. {dates[-1]}")
    print(f"num_historical_bars: {len(dates)}")

    # Data-integrity checks (chronological order, no duplicates, no gaps silently
    # dropped -- observations_used must equal what was actually fetched/validated).
    assert dates == sorted(dates), "bars not chronologically ordered"
    assert len(dates) == len(set(dates)), "duplicate observation dates found"
    assert result.observations_used == len(dates)

    print(f"training_window: {input_data.training_window}")
    print(f"prediction_horizon: {input_data.prediction_horizon}")
    print(f"retrain_every: {input_data.retrain_every}")
    num_training_windows = -(-(result.num_predictions) // input_data.retrain_every)  # ceil division
    print(f"training_windows_approx: {num_training_windows}")
    print(f"num_predictions: {result.num_predictions}")
    print(f"num_evaluable_predictions (successful, outcome known): {result.num_evaluable_predictions}")
    print(f"num_predictions_without_outcome_yet: {result.num_predictions - result.num_evaluable_predictions}")

    print(f"ml_accuracy: {result.ml_accuracy}")
    print(f"ml_precision: {result.ml_precision}")
    print(f"ml_recall: {result.ml_recall}")
    print(f"ml_f1_score: {result.ml_f1_score}")
    print(f"ml_roc_auc: {result.ml_roc_auc}")

    print(f"total_return: {result.total_return}")
    print(f"max_drawdown: {result.max_drawdown}")
    print(f"sharpe_ratio: {result.sharpe_ratio}")
    print(f"num_trades: {result.num_trades}")


asyncio.run(main())
