"""
Use Case: DeleteHoldingUseCase

Menghapus holding, dengan validasi kepemilikan.
"""

import uuid

from app.domain.exceptions.domain_exceptions import (
    HoldingNotFoundError,
    UnauthorizedHoldingAccessError,
)
from app.domain.repositories.holding_repository import HoldingRepository


class DeleteHoldingUseCase:
    """Use case untuk menghapus holding, dengan validasi kepemilikan."""

    def __init__(self, holding_repository: HoldingRepository) -> None:
        self._holding_repository = holding_repository

    async def execute(self, holding_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """Menjalankan alur penghapusan holding, dengan validasi kepemilikan."""
        holding = await self._holding_repository.find_by_id(holding_id)
        if holding is None:
            raise HoldingNotFoundError(f"Holding tidak ditemukan: {holding_id}")

        if holding.user_id != user_id:
            raise UnauthorizedHoldingAccessError(
                "Anda tidak memiliki akses untuk menghapus holding ini"
            )

        await self._holding_repository.delete(holding_id)
