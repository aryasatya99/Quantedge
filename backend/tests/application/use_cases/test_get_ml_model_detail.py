"""
Unit Tests: GetMLModelDetailUseCase
"""

from datetime import datetime, timezone

import pytest

from app.application.use_cases.get_ml_model_detail import GetMLModelDetailUseCase
from app.domain.entities.ml_signal import MLModelRecord
from app.domain.exceptions.domain_exceptions import ModelNotTrainedError
from app.infrastructure.ml.in_memory_ml_model_repository import InMemoryMLModelRepository


def _record(
    symbol="AAPL",
    model_name="xgboost_signal_v1",
    version="1.0",
    accuracy=0.61,
    precision=0.59,
    recall=0.63,
    f1_score=0.61,
    roc_auc=0.64,
) -> MLModelRecord:
    return MLModelRecord(
        symbol=symbol,
        model_name=model_name,
        model_version=version,
        fitted_model=object(),
        feature_columns=["return_1d"],
        trained_at=datetime.now(timezone.utc),
        buy_threshold=0.55,
        sell_threshold=0.45,
        accuracy=accuracy,
        precision=precision,
        recall=recall,
        f1_score=f1_score,
        roc_auc=roc_auc,
    )


class TestGetMLModelDetailUseCase:
    async def test_returns_metadata_for_existing_model(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record())
        use_case = GetMLModelDetailUseCase(repository)

        result = await use_case.execute("AAPL", "xgboost_signal_v1")

        assert result.symbol == "AAPL"
        assert result.model_name == "xgboost_signal_v1"
        assert result.model_version == "1.0"
        assert result.trained_at is not None

    async def test_returns_correct_metrics(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record(accuracy=0.7, precision=0.65, recall=0.68, f1_score=0.66, roc_auc=0.72))
        use_case = GetMLModelDetailUseCase(repository)

        result = await use_case.execute("AAPL", "xgboost_signal_v1")

        assert result.accuracy == 0.7
        assert result.precision == 0.65
        assert result.recall == 0.68
        assert result.f1_score == 0.66
        assert result.roc_auc == 0.72

    async def test_returns_buy_sell_thresholds(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record())
        use_case = GetMLModelDetailUseCase(repository)

        result = await use_case.execute("AAPL", "xgboost_signal_v1")

        assert result.buy_threshold == 0.55
        assert result.sell_threshold == 0.45

    async def test_unknown_model_raises_model_not_trained_error(self):
        repository = InMemoryMLModelRepository()
        use_case = GetMLModelDetailUseCase(repository)

        with pytest.raises(ModelNotTrainedError):
            await use_case.execute("AAPL", "never_trained")

    async def test_wrong_symbol_raises_model_not_trained_error(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record(symbol="AAPL"))
        use_case = GetMLModelDetailUseCase(repository)

        with pytest.raises(ModelNotTrainedError):
            await use_case.execute("MSFT", "xgboost_signal_v1")

    async def test_metrics_are_none_not_fabricated_for_legacy_record_without_metrics(self):
        """Record constructed without metrics (e.g. pre-existing/legacy) must surface None, never a fake value."""
        repository = InMemoryMLModelRepository()
        legacy_record = MLModelRecord(
            symbol="AAPL",
            model_name="legacy_model",
            model_version="1.0",
            fitted_model=object(),
            feature_columns=["return_1d"],
            trained_at=datetime.now(timezone.utc),
            buy_threshold=0.6,
            sell_threshold=0.4,
        )
        await repository.save(legacy_record)
        use_case = GetMLModelDetailUseCase(repository)

        result = await use_case.execute("AAPL", "legacy_model")

        assert result.accuracy is None
        assert result.precision is None
        assert result.recall is None
        assert result.f1_score is None
        assert result.roc_auc is None

    async def test_output_never_exposes_fitted_model_or_feature_columns(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record())
        use_case = GetMLModelDetailUseCase(repository)

        result = await use_case.execute("AAPL", "xgboost_signal_v1")

        output_fields = vars(result).keys()
        assert "fitted_model" not in output_fields
        assert "feature_columns" not in output_fields
