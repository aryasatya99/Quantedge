"""
Unit Tests: ListMLModelsUseCase
"""

from datetime import datetime, timezone

import pytest

from app.application.use_cases.list_ml_models import ListMLModelsUseCase
from app.domain.entities.ml_signal import MLModelRecord
from app.infrastructure.ml.in_memory_ml_model_repository import InMemoryMLModelRepository


def _record(symbol="AAPL", model_name="xgboost_signal_v1", version="1.0") -> MLModelRecord:
    return MLModelRecord(
        symbol=symbol,
        model_name=model_name,
        model_version=version,
        fitted_model=object(),
        feature_columns=["return_1d"],
        trained_at=datetime.now(timezone.utc),
        buy_threshold=0.6,
        sell_threshold=0.4,
    )


class TestListMLModelsUseCase:
    async def test_returns_empty_list_when_registry_is_empty(self):
        repository = InMemoryMLModelRepository()
        use_case = ListMLModelsUseCase(repository)

        results = await use_case.execute()

        assert results == []

    async def test_returns_safe_metadata_for_trained_models(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record(symbol="AAPL", model_name="xgboost_signal_v1", version="1.0"))
        use_case = ListMLModelsUseCase(repository)

        results = await use_case.execute()

        assert len(results) == 1
        result = results[0]
        assert result.symbol == "AAPL"
        assert result.model_name == "xgboost_signal_v1"
        assert result.model_version == "1.0"
        assert result.trained_at is not None

    async def test_never_exposes_fitted_model_or_feature_columns(self):
        """Only safe scalar metadata fields exist on the output DTO -- no opaque model object."""
        repository = InMemoryMLModelRepository()
        await repository.save(_record())
        use_case = ListMLModelsUseCase(repository)

        results = await use_case.execute()

        output_fields = vars(results[0]).keys()
        assert "fitted_model" not in output_fields
        assert "feature_columns" not in output_fields

    async def test_filters_by_symbol(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record(symbol="AAPL"))
        await repository.save(_record(symbol="MSFT"))
        use_case = ListMLModelsUseCase(repository)

        results = await use_case.execute(symbol="AAPL")

        assert len(results) == 1
        assert results[0].symbol == "AAPL"

    async def test_returns_multiple_models_for_same_symbol_different_names(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record(symbol="AAPL", model_name="xgboost_signal_v1"))
        await repository.save(_record(symbol="AAPL", model_name="xgboost_signal_v2"))
        use_case = ListMLModelsUseCase(repository)

        results = await use_case.execute(symbol="AAPL")

        assert {r.model_name for r in results} == {"xgboost_signal_v1", "xgboost_signal_v2"}
