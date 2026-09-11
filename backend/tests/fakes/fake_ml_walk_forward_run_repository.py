"""
Fake Repository: FakeMLWalkForwardRunRepository

Implementasi in-memory dari MLWalkForwardRunRepository untuk keperluan
unit testing, TANPA memerlukan PostgreSQL/Docker sama sekali.
"""

import uuid

from app.domain.entities.ml_walk_forward_run import MLWalkForwardRun
from app.domain.repositories.ml_walk_forward_run_repository import MLWalkForwardRunRepository


class FakeMLWalkForwardRunRepository(MLWalkForwardRunRepository):
    """Implementasi in-memory MLWalkForwardRunRepository, khusus untuk testing."""

    def __init__(self) -> None:
        self._storage: dict[uuid.UUID, MLWalkForwardRun] = {}

    async def save(self, run: MLWalkForwardRun) -> MLWalkForwardRun:
        self._storage[run.id] = run
        return run

    async def find_by_id(self, run_id: uuid.UUID) -> MLWalkForwardRun | None:
        return self._storage.get(run_id)

    async def find_all_by_user(self, user_id: uuid.UUID) -> list[MLWalkForwardRun]:
        return [r for r in self._storage.values() if r.user_id == user_id]

    async def delete(self, run_id: uuid.UUID) -> None:
        self._storage.pop(run_id, None)
