"""
Fake Repository: FakeStrategyRepository

Implementasi in-memory dari StrategyRepository untuk keperluan unit
testing, TANPA memerlukan PostgreSQL/Docker sama sekali.
"""

import uuid

from app.domain.entities.strategy_definition import StrategyDefinition
from app.domain.repositories.strategy_repository import StrategyRepository


class FakeStrategyRepository(StrategyRepository):
    """Implementasi in-memory StrategyRepository, khusus untuk testing."""

    def __init__(self) -> None:
        self._storage: dict[uuid.UUID, StrategyDefinition] = {}

    async def save(self, strategy: StrategyDefinition) -> StrategyDefinition:
        self._storage[strategy.id] = strategy
        return strategy

    async def find_by_id(self, strategy_id: uuid.UUID) -> StrategyDefinition | None:
        return self._storage.get(strategy_id)

    async def find_all_by_user(self, user_id: uuid.UUID) -> list[StrategyDefinition]:
        return [s for s in self._storage.values() if s.user_id == user_id]

    async def delete(self, strategy_id: uuid.UUID) -> None:
        self._storage.pop(strategy_id, None)
