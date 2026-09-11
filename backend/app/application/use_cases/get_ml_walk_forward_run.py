"""
Use Case: GetMLWalkForwardRunUseCase / ListMLWalkForwardRunsUseCase
"""

import uuid

from app.application.dto.ml_walk_forward_run_dto import MLWalkForwardRunOutput
from app.application.use_cases.save_ml_walk_forward_run import ml_walk_forward_run_to_output
from app.domain.exceptions.domain_exceptions import (
    MLWalkForwardRunNotFoundError,
    UnauthorizedMLWalkForwardRunAccessError,
)
from app.domain.repositories.ml_walk_forward_run_repository import MLWalkForwardRunRepository


class GetMLWalkForwardRunUseCase:
    """Use case untuk mengambil satu MLWalkForwardRun -- WAJIB cek ownership."""

    def __init__(self, run_repository: MLWalkForwardRunRepository) -> None:
        self._run_repository = run_repository

    async def execute(self, run_id: uuid.UUID, user_id: uuid.UUID) -> MLWalkForwardRunOutput:
        run = await self._run_repository.find_by_id(run_id)
        if run is None:
            raise MLWalkForwardRunNotFoundError(
                f"Walk-forward run dengan id {run_id} tidak ditemukan"
            )
        if run.user_id != user_id:
            raise UnauthorizedMLWalkForwardRunAccessError(
                "Anda tidak memiliki akses untuk melihat walk-forward run ini"
            )

        return ml_walk_forward_run_to_output(run)


class ListMLWalkForwardRunsUseCase:
    """Use case untuk mengambil seluruh MLWalkForwardRun milik user."""

    def __init__(self, run_repository: MLWalkForwardRunRepository) -> None:
        self._run_repository = run_repository

    async def execute(self, user_id: uuid.UUID) -> list[MLWalkForwardRunOutput]:
        runs = await self._run_repository.find_all_by_user(user_id)
        return [ml_walk_forward_run_to_output(r) for r in runs]
