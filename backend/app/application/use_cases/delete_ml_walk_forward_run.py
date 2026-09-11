"""
Use Case: DeleteMLWalkForwardRunUseCase
"""

import uuid

from app.domain.exceptions.domain_exceptions import (
    MLWalkForwardRunNotFoundError,
    UnauthorizedMLWalkForwardRunAccessError,
)
from app.domain.repositories.ml_walk_forward_run_repository import MLWalkForwardRunRepository


class DeleteMLWalkForwardRunUseCase:
    """Use case untuk menghapus MLWalkForwardRun milik user -- WAJIB cek ownership."""

    def __init__(self, run_repository: MLWalkForwardRunRepository) -> None:
        self._run_repository = run_repository

    async def execute(self, run_id: uuid.UUID, user_id: uuid.UUID) -> None:
        run = await self._run_repository.find_by_id(run_id)
        if run is None:
            raise MLWalkForwardRunNotFoundError(
                f"Walk-forward run dengan id {run_id} tidak ditemukan"
            )
        if run.user_id != user_id:
            raise UnauthorizedMLWalkForwardRunAccessError(
                "Anda tidak memiliki akses untuk menghapus walk-forward run ini"
            )

        await self._run_repository.delete(run_id)
