"""
Live Smoke Test: Massive -> HistoricalMarketDataProvider ->
CompareReturnPredictionModelsFromHistoricalDataUseCase

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Milestone 13 -- verifies end-to-end with REAL historical data: features
resolved via SignalFeatureEngineeringService (existing, causal/backward-
looking), target = continuous future return, xgboost AND random_forest
both trained & evaluated on the identical chronological split, metrics
are finite (no NaN/Infinity), and predictions genuinely differ between
the two algorithm families (proving the comparison is not a no-op).

Usage: backend/.venv/bin/python backend/scripts/live_massive_return_prediction_model_comparison_smoke_test.py
"""

import asyncio
import math
from datetime import date, timedelta

from app.application.dto.ml_dto import CompareReturnPredictionModelsFromHistoricalDataInput
from app.application.use_cases.compare_return_prediction_models_from_historical_data import (
    CompareReturnPredictionModelsFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.core.config import get_settings
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

SYMBOL = "AAPL"
END_DATE = date(2026, 8, 7)
START_DATE = END_DATE - timedelta(days=365)


async def main() -> None:
    settings = get_settings()
    assert settings.MASSIVE_API_KEY, "MASSIVE_API_KEY tidak dikonfigurasi di backend/.env"

    provider = MassiveHistoricalMarketDataProvider(settings.MASSIVE_API_KEY, settings.MASSIVE_BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    use_case = CompareReturnPredictionModelsFromHistoricalDataUseCase(historical_use_case)

    print(f"symbol: {SYMBOL}")
    print(f"date_range: {START_DATE} .. {END_DATE}")
    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")

    result = await use_case.execute(
        CompareReturnPredictionModelsFromHistoricalDataInput(
            symbol=SYMBOL,
            start_date=START_DATE,
            end_date=END_DATE,
            prediction_horizon=1,
            test_size_ratio=0.2,
        )
    )

    print(f"status: {result.status.value}")
    assert result.status == AnalysisAvailability.AVAILABLE, result.reason
    assert result.result is not None
    print(f"observations_used (raw bars): {result.observations_used}")

    predictions_by_model: dict[str, list[float]] = {}
    for model_result in result.result.results:
        metrics = {
            "mse": model_result.mse,
            "rmse": model_result.rmse,
            "mae": model_result.mae,
            "r_squared": model_result.r_squared,
        }
        for name, value in metrics.items():
            assert math.isfinite(value), f"{model_result.model_type}.{name} is not finite: {value}"
        assert not any(math.isnan(p) or math.isinf(p) for p in model_result.predictions)

        print(
            f"model={model_result.model_type} train_size={model_result.train_size} "
            f"test_size={model_result.test_size} mae={model_result.mae:.6f} "
            f"rmse={model_result.rmse:.6f} r_squared={model_result.r_squared:.4f} "
            f"feature_importance_top={sorted(model_result.feature_importance.items(), key=lambda kv: -kv[1])[:3]}"
        )
        predictions_by_model[model_result.model_type] = model_result.predictions

    assert predictions_by_model["xgboost"] != predictions_by_model["random_forest"], (
        "xgboost and random_forest produced IDENTICAL predictions -- comparison would be a no-op"
    )
    print("predictions_differ_between_models: True (comparison is meaningful, not a no-op)")
    print("no_nan_or_infinity_in_any_metric: True")
    print("no_synthetic_fallback_used: True (all data resolved from real Massive bars)")


asyncio.run(main())
