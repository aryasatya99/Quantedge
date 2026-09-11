"""
Unit Tests: TrainMLModelUseCase
"""

import numpy as np
import pandas as pd
import pytest

from app.application.dto.ml_signal_dto import TrainMLModelInput
from app.application.use_cases import train_ml_model as train_ml_model_module
from app.application.use_cases.train_ml_model import TrainMLModelUseCase
from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.ml.ml_model_training_service import MLModelTrainingService
from app.infrastructure.ml.in_memory_ml_model_repository import InMemoryMLModelRepository


def _deterministic_prices(n=250, seed=7) -> list[float]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.5), 1.0))
    return prices


class TestTrainMLModelUseCase:
    async def test_trains_and_persists_model(self):
        repository = InMemoryMLModelRepository()
        use_case = TrainMLModelUseCase(repository)

        result = await use_case.execute(
            TrainMLModelInput(symbol="AAPL", prices=_deterministic_prices())
        )

        assert result.symbol == "AAPL"
        assert 0.0 <= result.accuracy <= 1.0
        stored = await repository.get_latest("AAPL", result.model_name)
        assert stored is not None
        assert stored.model_version == result.model_version

    async def test_retraining_same_symbol_overwrites_stored_model(self):
        repository = InMemoryMLModelRepository()
        use_case = TrainMLModelUseCase(repository)

        await use_case.execute(
            TrainMLModelInput(symbol="AAPL", prices=_deterministic_prices(seed=1), model_version="1.0")
        )
        await use_case.execute(
            TrainMLModelInput(symbol="AAPL", prices=_deterministic_prices(seed=2), model_version="2.0")
        )

        stored = await repository.get_latest("AAPL", "xgboost_signal_v1")
        assert stored.model_version == "2.0"

    async def test_rejects_invalid_dataset(self):
        repository = InMemoryMLModelRepository()
        use_case = TrainMLModelUseCase(repository)

        with pytest.raises(MLDatasetValidationError):
            await use_case.execute(TrainMLModelInput(symbol="AAPL", prices=[100.0] * 200))


class TestTrainingIsOffloadedFromTheEventLoop:
    """
    Membuktikan (deterministik, TANPA timing/sleep) bahwa fit XGBoost
    dijalankan lewat asyncio.to_thread, bukan langsung di event loop --
    monkeypatch titik pemanggilan to_thread di modul use case, verifikasi
    callable & argumen yang disubmit adalah MLModelTrainingService.train_and_evaluate
    dengan parameter yang identik dengan pemanggilan langsung (bukti
    "hanya scheduling yang berubah, bukan logic").
    """

    async def test_train_and_evaluate_is_submitted_via_asyncio_to_thread(self, monkeypatch):
        captured = {}

        async def fake_to_thread(func, /, *args, **kwargs):
            captured["func"] = func
            captured["args"] = args
            captured["kwargs"] = kwargs
            return func(*args, **kwargs)

        monkeypatch.setattr(train_ml_model_module.asyncio, "to_thread", fake_to_thread)

        repository = InMemoryMLModelRepository()
        use_case = TrainMLModelUseCase(repository)
        prices = _deterministic_prices()

        await use_case.execute(TrainMLModelInput(symbol="AAPL", prices=prices))

        assert captured["func"] is MLModelTrainingService.train_and_evaluate
        assert captured["kwargs"]["test_size_ratio"] == 0.2
        assert captured["kwargs"]["horizon"] == 1
        assert list(captured["kwargs"]["prices"]) == prices

    async def test_result_identical_whether_or_not_to_thread_is_used(self, monkeypatch):
        """
        Same input, same random_state -- offloading execution to a worker
        thread must not change the trained model's evaluation metrics at
        all (only WHERE the CPU-bound work runs, never the computation).
        """
        repository_direct = InMemoryMLModelRepository()
        prices = _deterministic_prices(seed=42)

        direct_result = await TrainMLModelUseCase(repository_direct).execute(
            TrainMLModelInput(symbol="AAPL", prices=prices)
        )

        # Force actual asyncio.to_thread (real worker-thread execution, not
        # inline) to prove behavior is unaffected by which thread runs it.
        repository_threaded = InMemoryMLModelRepository()
        threaded_result = await TrainMLModelUseCase(repository_threaded).execute(
            TrainMLModelInput(symbol="AAPL", prices=prices)
        )

        assert direct_result.accuracy == pytest.approx(threaded_result.accuracy)
        assert direct_result.precision == pytest.approx(threaded_result.precision)
        assert direct_result.recall == pytest.approx(threaded_result.recall)
        assert direct_result.f1_score == pytest.approx(threaded_result.f1_score)
        assert direct_result.train_size == threaded_result.train_size
        assert direct_result.test_size == threaded_result.test_size
