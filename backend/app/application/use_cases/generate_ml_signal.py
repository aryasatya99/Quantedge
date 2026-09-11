"""
Use Case: GenerateMLSignalUseCase

Menghasilkan MLSignal untuk satu symbol memakai model YANG SUDAH
DILATIH SEBELUMNYA (lewat TrainMLModelUseCase) -- TIDAK melatih ulang
di sini. Melempar ModelNotTrainedError jika belum ada model tersimpan
untuk (symbol, model_name) -- TIDAK PERNAH mengembalikan sinyal palsu
sebagai fallback.
"""

import pandas as pd

from app.application.dto.ml_signal_dto import GenerateMLSignalInput, GenerateMLSignalOutput
from app.domain.exceptions.domain_exceptions import ModelNotTrainedError
from app.domain.repositories.ml_model_repository import MLModelRepository
from app.domain.services.ml.ml_model_training_service import MLModelTrainingService
from app.domain.services.ml.ml_signal_service import MLSignalService


class GenerateMLSignalUseCase:
    """Use case untuk menghasilkan MLSignal dari model yang sudah tersimpan."""

    def __init__(self, model_repository: MLModelRepository) -> None:
        self._model_repository = model_repository

    async def execute(self, input_data: GenerateMLSignalInput) -> GenerateMLSignalOutput:
        record = await self._model_repository.get_latest(input_data.symbol, input_data.model_name)
        if record is None:
            raise ModelNotTrainedError(
                f"Belum ada model '{input_data.model_name}' yang dilatih untuk symbol "
                f"{input_data.symbol}. Panggil POST /ml/train terlebih dahulu."
            )

        prices = pd.Series(input_data.prices)
        probability_up = MLModelTrainingService.predict_probability_up(record.fitted_model, prices)

        signal = MLSignalService.generate_signal(
            symbol=input_data.symbol,
            probability_up=probability_up,
            model_name=record.model_name,
            model_version=record.model_version,
            buy_threshold=record.buy_threshold,
            sell_threshold=record.sell_threshold,
        )

        return GenerateMLSignalOutput(
            symbol=signal.symbol,
            signal=signal.signal,
            probability=signal.probability,
            model_name=signal.model_name,
            model_version=signal.model_version,
            generated_at=signal.generated_at,
        )
