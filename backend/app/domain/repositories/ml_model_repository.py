"""
Repository Interface: MLModelRepository

Abstraksi persistensi model ML terlatih -- domain/application TIDAK
BOLEH tahu apakah implementasinya in-memory, file, atau database.
Lihat InMemoryMLModelRepository untuk implementasi milestone pertama
ini (in-process, hilang saat restart -- lihat docstring-nya untuk
alasan lengkap kenapa itu batasan yang jujur, bukan bug).
"""

from abc import ABC, abstractmethod

from app.domain.entities.ml_signal import MLModelRecord


class MLModelRepository(ABC):
    """Kontrak abstrak untuk menyimpan & mengambil model ML terlatih."""

    @abstractmethod
    async def save(self, record: MLModelRecord) -> None:
        """Menyimpan record model, menimpa record lama untuk (symbol, model_name) yang sama."""
        raise NotImplementedError

    @abstractmethod
    async def get_latest(self, symbol: str, model_name: str) -> MLModelRecord | None:
        """Mengambil record model terbaru untuk (symbol, model_name), atau None jika belum pernah dilatih."""
        raise NotImplementedError

    @abstractmethod
    async def find_all(self, symbol: str | None = None) -> list[MLModelRecord]:
        """
        Mengambil seluruh record model yang tersimpan -- dipakai untuk
        model discovery (lihat ListMLModelsUseCase), BUKAN untuk
        inference. `symbol` opsional untuk filter (None = semua symbol).
        """
        raise NotImplementedError
