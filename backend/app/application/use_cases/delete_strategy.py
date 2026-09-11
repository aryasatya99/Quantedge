"""
Use Case: DeleteStrategyUseCase
"""

import uuid

from app.domain.exceptions.domain_exceptions import (
    StrategyNotFoundError,
    UnauthorizedStrategyAccessError,
)
from app.domain.repositories.strategy_repository import StrategyRepository


class DeleteStrategyUseCase:
    """Use case untuk menghapus StrategyDefinition milik user -- WAJIB cek ownership."""

    def __init__(self, strategy_repository: StrategyRepository) -> None:
        self._strategy_repository = strategy_repository

    async def execute(self, strategy_id: uuid.UUID, user_id: uuid.UUID) -> None:
        strategy = await self._strategy_repository.find_by_id(strategy_id)
        if strategy is None:
            raise StrategyNotFoundError(f"Strategy dengan id {strategy_id} tidak ditemukan")
        if strategy.user_id != user_id:
            raise UnauthorizedStrategyAccessError(
                "Anda tidak memiliki akses untuk menghapus strategy ini"
            )

        await self._strategy_repository.delete(strategy_id)
