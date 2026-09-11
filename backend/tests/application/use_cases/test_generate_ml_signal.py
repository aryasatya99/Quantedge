"""
Unit Tests: GenerateMLSignalUseCase
"""

import numpy as np
import pytest

from app.application.dto.ml_signal_dto import GenerateMLSignalInput, TrainMLModelInput
from app.application.use_cases.generate_ml_signal import GenerateMLSignalUseCase
from app.application.use_cases.train_ml_model import TrainMLModelUseCase
from app.domain.entities.ml_signal import MLSignalType
from app.domain.exceptions.domain_exceptions import ModelNotTrainedError
from app.infrastructure.ml.in_memory_ml_model_repository import InMemoryMLModelRepository


def _deterministic_prices(n=250, seed=7) -> list[float]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.5), 1.0))
    return prices


class TestGenerateMLSignalUseCase:
    async def test_raises_when_no_model_trained(self):
        repository = InMemoryMLModelRepository()
        use_case = GenerateMLSignalUseCase(repository)

        with pytest.raises(ModelNotTrainedError):
            await use_case.execute(
                GenerateMLSignalInput(symbol="AAPL", prices=_deterministic_prices())
            )

    async def test_generates_signal_using_previously_trained_model(self):
        repository = InMemoryMLModelRepository()
        prices = _deterministic_prices()

        await TrainMLModelUseCase(repository).execute(
            TrainMLModelInput(symbol="AAPL", prices=prices)
        )
        result = await GenerateMLSignalUseCase(repository).execute(
            GenerateMLSignalInput(symbol="AAPL", prices=prices)
        )

        assert result.symbol == "AAPL"
        assert isinstance(result.signal, MLSignalType)
        assert 0.0 <= result.probability <= 1.0
        assert result.model_name == "xgboost_signal_v1"

    async def test_different_symbol_does_not_reuse_another_symbols_model(self):
        repository = InMemoryMLModelRepository()
        prices = _deterministic_prices()

        await TrainMLModelUseCase(repository).execute(
            TrainMLModelInput(symbol="AAPL", prices=prices)
        )

        with pytest.raises(ModelNotTrainedError):
            await GenerateMLSignalUseCase(repository).execute(
                GenerateMLSignalInput(symbol="MSFT", prices=prices)
            )
