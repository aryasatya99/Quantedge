"""
Fake Repository: FakeHoldingRepository

Implementasi in-memory dari HoldingRepository untuk keperluan unit
testing use case, TANPA memerlukan PostgreSQL/Docker sama sekali.
Menyimpan data di dictionary Python biasa yang di-reset setiap kali
instance baru dibuat (setiap test method dapat instance bersih).
"""

import uuid

from app.domain.entities.holding import Holding
from app.domain.repositories.holding_repository import HoldingRepository


class FakeHoldingRepository(HoldingRepository):
    """Implementasi in-memory HoldingRepository, khusus untuk testing."""

    def __init__(self) -> None:
        self._storage: dict[uuid.UUID, Holding] = {}

    async def save(self, holding: Holding) -> Holding:
        self._storage[holding.id] = holding
        return holding

    async def add_or_average_in(self, holding: Holding) -> Holding:
        """
        Replikasi in-memory dari perilaku atomik PostgreSQLHoldingRepository
        (insert baru, atau average-in ke holding yang sudah ada untuk
        user_id+symbol yang sama). CATATAN: implementasi ini TIDAK
        menjamin atomicity sungguhan terhadap concurrent request -- dict
        Python biasa tidak punya row-level lock. Untuk unit test murni
        (sequential, satu use case dipanggil setelah yang lain selesai)
        ini cukup karena tidak ada I/O nyata yang bisa diinterleave di
        antara baca dan tulis. Test race condition sungguhan WAJIB
        menyentuh PostgreSQL asli -- lihat
        tests/integration/test_add_holding_concurrency.py.
        """
        existing = await self.find_by_user_and_symbol(holding.user_id, str(holding.symbol))

        if existing is None:
            self._storage[holding.id] = holding
            return holding

        new_quantity = existing.quantity + holding.quantity
        new_total_cost = existing.total_cost() + holding.total_cost()
        new_average_price = new_total_cost / new_quantity
        existing.update_position(new_quantity, new_average_price)
        self._storage[existing.id] = existing
        return existing

    async def find_by_id(self, holding_id: uuid.UUID) -> Holding | None:
        return self._storage.get(holding_id)

    async def find_all_by_user(self, user_id: uuid.UUID) -> list[Holding]:
        return [h for h in self._storage.values() if h.user_id == user_id]

    async def find_by_user_and_symbol(self, user_id: uuid.UUID, symbol: str) -> Holding | None:
        for holding in self._storage.values():
            if holding.user_id == user_id and str(holding.symbol) == symbol:
                return holding
        return None

    async def delete(self, holding_id: uuid.UUID) -> None:
        self._storage.pop(holding_id, None)
