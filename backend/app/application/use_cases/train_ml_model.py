"""
Use Case: TrainMLModelUseCase

Melatih model ML Signal Engine dari deret harga close yang dikirim
caller (bukan dari Historical Market Data infra -- pola input yang
SAMA dengan endpoint lama POST /ml/predict-direction, dipertahankan
apa adanya terlepas dari vendor historical data mana yang aktif),
lalu menyimpan model terlatih ke
MLModelRepository supaya bisa dipakai GenerateMLSignalUseCase tanpa
melatih ulang setiap request.
"""

import asyncio

import pandas as pd

from app.application.dto.ml_signal_dto import TrainMLModelInput, TrainMLModelOutput
from app.domain.entities.ml_signal import MLModelRecord
from app.domain.repositories.ml_model_repository import MLModelRepository
from app.domain.services.ml.ml_model_training_service import MLModelTrainingService


class TrainMLModelUseCase:
    """Use case untuk melatih, mengevaluasi, dan menyimpan model ML Signal Engine."""

    def __init__(self, model_repository: MLModelRepository) -> None:
        self._model_repository = model_repository

    async def execute(self, input_data: TrainMLModelInput) -> TrainMLModelOutput:
        prices = pd.Series(input_data.prices)

        # Fit XGBoost adalah operasi CPU-heavy sinkron -- dijalankan lewat
        # asyncio.to_thread supaya tidak memblokir event loop FastAPI (pola
        # yang sama dengan SMTPEmailRepository._send_sync). Tidak ada logic
        # training/evaluasi yang berubah, hanya scheduling eksekusinya.
        result = await asyncio.to_thread(
            MLModelTrainingService.train_and_evaluate,
            prices=prices,
            test_size_ratio=input_data.test_size_ratio,
            horizon=input_data.horizon,
        )

        record = MLModelRecord(
            symbol=input_data.symbol,
            model_name=input_data.model_name,
            model_version=input_data.model_version,
            fitted_model=result.fitted_model,
            feature_columns=result.feature_columns,
            trained_at=pd.Timestamp.now(tz="UTC").to_pydatetime(),
            buy_threshold=input_data.buy_threshold,
            sell_threshold=input_data.sell_threshold,
            accuracy=result.accuracy,
            precision=result.precision,
            recall=result.recall,
            f1_score=result.f1_score,
            roc_auc=result.roc_auc,
        )
        await self._model_repository.save(record)

        return TrainMLModelOutput(
            symbol=input_data.symbol,
            model_name=input_data.model_name,
            model_version=input_data.model_version,
            accuracy=result.accuracy,
            precision=result.precision,
            recall=result.recall,
            f1_score=result.f1_score,
            roc_auc=result.roc_auc,
            baseline_accuracy=result.baseline_accuracy,
            train_size=result.train_size,
            test_size=result.test_size,
            trained_at=record.trained_at,
        )
