"""
Repository Interface: MLWalkForwardRunRepository

Abstraksi persistensi untuk MLWalkForwardRun -- domain/application
TIDAK BOLEH tahu apakah implementasinya PostgreSQL atau lainnya. Lihat
PostgreSQLMLWalkForwardRunRepository untuk implementasi konkret,
pola yang SAMA dengan StrategyRepository.
"""

import uuid
from abc import ABC, abstractmethod

from app.domain.entities.ml_walk_forward_run import MLWalkForwardRun


class MLWalkForwardRunRepository(ABC):
    """Kontrak abstrak untuk menyimpan & mengambil MLWalkForwardRun."""

    @abstractmethod
    async def save(self, run: MLWalkForwardRun) -> MLWalkForwardRun:
        raise NotImplementedError

    @abstractmethod
    async def find_by_id(self, run_id: uuid.UUID) -> MLWalkForwardRun | None:
        raise NotImplementedError

    @abstractmethod
    async def find_all_by_user(self, user_id: uuid.UUID) -> list[MLWalkForwardRun]:
        raise NotImplementedError

    @abstractmethod
    async def delete(self, run_id: uuid.UUID) -> None:
        raise NotImplementedError
