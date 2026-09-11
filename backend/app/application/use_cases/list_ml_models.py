"""
Use Case: ListMLModelsUseCase

Model discovery -- mengekspos MLModelRepository yang SUDAH ADA (bukan
registry kedua) sebagai metadata AMAN untuk Strategy Builder (picker
model_name) dan client lain, TANPA logic ML baru apa pun. Model bersifat
GLOBAL (bukan milik user), lihat MLModelRecord & InMemoryMLModelRepository
-- endpoint ini SENGAJA tidak butuh JWT, konsisten dengan POST
/ml/train & POST /ml/signal yang sudah ada.
"""

from app.application.dto.ml_signal_dto import MLModelSummaryOutput
from app.domain.repositories.ml_model_repository import MLModelRepository


class ListMLModelsUseCase:
    """Use case untuk menampilkan metadata model ML terlatih yang tersedia (read-only)."""

    def __init__(self, model_repository: MLModelRepository) -> None:
        self._model_repository = model_repository

    async def execute(self, symbol: str | None = None) -> list[MLModelSummaryOutput]:
        records = await self._model_repository.find_all(symbol)
        return [
            MLModelSummaryOutput(
                symbol=record.symbol,
                model_name=record.model_name,
                model_version=record.model_version,
                trained_at=record.trained_at,
            )
            for record in records
        ]
