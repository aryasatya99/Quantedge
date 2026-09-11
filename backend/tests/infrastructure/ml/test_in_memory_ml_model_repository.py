"""
Unit Tests: InMemoryMLModelRepository
"""

from datetime import datetime, timezone

import pytest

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


class TestInMemoryMLModelRepository:
    async def test_get_latest_returns_none_when_never_trained(self):
        repository = InMemoryMLModelRepository()
        result = await repository.get_latest("AAPL", "xgboost_signal_v1")
        assert result is None

    async def test_save_then_get_latest_returns_saved_record(self):
        repository = InMemoryMLModelRepository()
        record = _record()

        await repository.save(record)
        result = await repository.get_latest("AAPL", "xgboost_signal_v1")

        assert result is record

    async def test_retraining_overwrites_previous_record_for_same_key(self):
        repository = InMemoryMLModelRepository()
        old_record = _record(version="1.0")
        new_record = _record(version="2.0")

        await repository.save(old_record)
        await repository.save(new_record)
        result = await repository.get_latest("AAPL", "xgboost_signal_v1")

        assert result.model_version == "2.0"

    async def test_models_are_isolated_per_symbol_no_cross_symbol_leakage(self):
        repository = InMemoryMLModelRepository()
        aapl_record = _record(symbol="AAPL")
        msft_record = _record(symbol="MSFT")

        await repository.save(aapl_record)
        await repository.save(msft_record)

        assert (await repository.get_latest("AAPL", "xgboost_signal_v1")).symbol == "AAPL"
        assert (await repository.get_latest("MSFT", "xgboost_signal_v1")).symbol == "MSFT"

    async def test_models_are_isolated_per_model_name(self):
        repository = InMemoryMLModelRepository()
        v1 = _record(model_name="xgboost_signal_v1")
        v2 = _record(model_name="xgboost_signal_v2")

        await repository.save(v1)
        await repository.save(v2)

        assert (await repository.get_latest("AAPL", "xgboost_signal_v1")).model_name == "xgboost_signal_v1"
        assert (await repository.get_latest("AAPL", "xgboost_signal_v2")).model_name == "xgboost_signal_v2"


class TestFindAll:
    async def test_returns_empty_list_when_no_models_trained(self):
        repository = InMemoryMLModelRepository()
        assert await repository.find_all() == []

    async def test_returns_all_trained_models_across_symbols(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record(symbol="AAPL"))
        await repository.save(_record(symbol="MSFT"))

        results = await repository.find_all()

        assert {r.symbol for r in results} == {"AAPL", "MSFT"}

    async def test_filters_by_symbol_when_provided(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record(symbol="AAPL"))
        await repository.save(_record(symbol="MSFT"))

        results = await repository.find_all(symbol="AAPL")

        assert len(results) == 1
        assert results[0].symbol == "AAPL"

    async def test_symbol_filter_with_no_matches_returns_empty_list(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record(symbol="AAPL"))

        results = await repository.find_all(symbol="UNKNOWN")

        assert results == []

    async def test_retraining_does_not_create_duplicate_entries(self):
        repository = InMemoryMLModelRepository()
        await repository.save(_record(symbol="AAPL", version="1.0"))
        await repository.save(_record(symbol="AAPL", version="2.0"))

        results = await repository.find_all()

        assert len(results) == 1
        assert results[0].model_version == "2.0"
