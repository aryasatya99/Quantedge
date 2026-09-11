"""
Repository Interface: StrategyRepository

Abstraksi untuk operasi persistence terkait StrategyDefinition.
Mengikuti pola yang sama persis dengan HoldingRepository/
WatchlistRepository.
"""

import uuid
from abc import ABC, abstractmethod

from app.domain.entities.strategy_definition import StrategyDefinition


class StrategyRepository(ABC):
    """Kontrak abstrak untuk operasi persistence terkait StrategyDefinition."""

    @abstractmethod
    async def save(self, strategy: StrategyDefinition) -> StrategyDefinition:
        """Menyimpan strategy baru atau memperbarui strategy yang sudah ada."""
        raise NotImplementedError

    @abstractmethod
    async def find_by_id(self, strategy_id: uuid.UUID) -> StrategyDefinition | None:
        """Mencari strategy berdasarkan ID. Mengembalikan None jika tidak ada."""
        raise NotImplementedError

    @abstractmethod
    async def find_all_by_user(self, user_id: uuid.UUID) -> list[StrategyDefinition]:
        """Mengambil semua strategy milik satu user."""
        raise NotImplementedError

    @abstractmethod
    async def delete(self, strategy_id: uuid.UUID) -> None:
        """Menghapus strategy berdasarkan ID."""
        raise NotImplementedError
