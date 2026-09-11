"""
Repository Interface: HoldingRepository

Abstraksi untuk operasi persistence terkait Holding. Mengikuti pola
yang sama dengan UserRepository (Milestone 2) -- use case akan
bergantung pada interface ini, bukan implementasi konkret PostgreSQL.
"""

import uuid
from abc import ABC, abstractmethod

from app.domain.entities.holding import Holding


class HoldingRepository(ABC):
    """Kontrak abstrak untuk operasi persistence terkait Holding."""

    @abstractmethod
    async def save(self, holding: Holding) -> Holding:
        """Menyimpan holding baru atau memperbarui holding yang sudah ada."""
        raise NotImplementedError

    @abstractmethod
    async def add_or_average_in(self, holding: Holding) -> Holding:
        """
        Menyisipkan holding baru, atau (kalau user sudah punya holding untuk
        symbol yang sama) menggabungkan quantity & average_buy_price ke
        holding yang sudah ada -- SEMUANYA dalam SATU operasi atomik.

        Berbeda dari save(): method ini WAJIB atomik terhadap request
        konkuren untuk (user_id, symbol) yang sama -- implementasi TIDAK
        boleh melakukan baca-lalu-tulis terpisah (find_by_user_and_symbol
        lalu save) karena itu rentan lost-update race condition saat dua
        request datang bersamaan.
        """
        raise NotImplementedError

    @abstractmethod
    async def find_by_id(self, holding_id: uuid.UUID) -> Holding | None:
        """Mencari holding berdasarkan ID. Mengembalikan None jika tidak ada."""
        raise NotImplementedError

    @abstractmethod
    async def find_all_by_user(self, user_id: uuid.UUID) -> list[Holding]:
        """Mengambil semua holding milik satu user."""
        raise NotImplementedError

    @abstractmethod
    async def find_by_user_and_symbol(
        self, user_id: uuid.UUID, symbol: str
    ) -> Holding | None:
        """Mencari holding milik user untuk symbol tertentu (untuk cek duplikat)."""
        raise NotImplementedError

    @abstractmethod
    async def delete(self, holding_id: uuid.UUID) -> None:
        """Menghapus holding berdasarkan ID."""
        raise NotImplementedError
