"""
Use Case: GetMLModelDetailUseCase

Model detail -- mengekspos MLModelRepository yang SUDAH ADA (reuse
get_latest(), method yang SAMA dipakai GenerateMLSignalUseCase) sebagai
metadata + metrik evaluasi AMAN untuk satu model, TANPA logic ML baru
apa pun. Model bersifat GLOBAL (bukan milik user, lihat
ListMLModelsUseCase) -- endpoint ini SENGAJA tidak butuh JWT, konsisten
dengan GET /ml/models yang sudah ada.
"""

from app.application.dto.ml_signal_dto import MLModelDetailOutput
from app.domain.exceptions.domain_exceptions import ModelNotTrainedError
from app.domain.repositories.ml_model_repository import MLModelRepository


class GetMLModelDetailUseCase:
    """Use case untuk menampilkan metadata + metrik evaluasi satu model ML terlatih (read-only)."""

    def __init__(self, model_repository: MLModelRepository) -> None:
        self._model_repository = model_repository

    async def execute(self, symbol: str, model_name: str) -> MLModelDetailOutput:
        record = await self._model_repository.get_latest(symbol, model_name)
        if record is None:
            raise ModelNotTrainedError(
                f"Belum ada model '{model_name}' yang dilatih untuk symbol {symbol}."
            )

        return MLModelDetailOutput(
            symbol=record.symbol,
            model_name=record.model_name,
            model_version=record.model_version,
            trained_at=record.trained_at,
            accuracy=record.accuracy,
            precision=record.precision,
            recall=record.recall,
            f1_score=record.f1_score,
            roc_auc=record.roc_auc,
            buy_threshold=record.buy_threshold,
            sell_threshold=record.sell_threshold,
        )
