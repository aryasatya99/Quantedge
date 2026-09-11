"""
Infrastructure Implementation: InMemoryMLModelRepository

BATASAN MILESTONE PERTAMA -- PENYIMPANAN IN-PROCESS, BUKAN PERSISTEN:
Model terlatih disimpan di dict Python di memory proses backend --
HILANG saat proses restart/deploy ulang. TIDAK memakai pickle/joblib
untuk serialisasi (lihat brief task Step 9: "DO NOT store arbitrary
Python objects directly in PostgreSQL" & "no pickle deserialization of
untrusted user input") -- objek model tetap sebagai objek Python murni
di memory, tidak pernah di-serialize/deserialize dari sumber
eksternal/untrusted sama sekali, jadi tidak ada permukaan serangan
deserialization di sini.

CARA UPGRADE KE PERSISTENSI SUNGGUHAN DI MASA DEPAN:
Buat implementasi baru MLModelRepository (mis. model artifact
disimpan ke object storage/filesystem terkontrol lewat
model_serializer terpisah, metadata di PostgreSQL) lalu ganti binding
di app/presentation/dependencies/ml_dependencies.py. TIDAK ADA
perubahan lain yang diperlukan -- use case (TrainMLModelUseCase,
GenerateMLSignalUseCase) sudah bergantung pada abstraksi
MLModelRepository, bukan implementasi konkret ini.
"""

import asyncio

from app.domain.entities.ml_signal import MLModelRecord
from app.domain.repositories.ml_model_repository import MLModelRepository


class InMemoryMLModelRepository(MLModelRepository):
    """Implementasi MLModelRepository yang menyimpan model terlatih di memory proses."""

    def __init__(self) -> None:
        self._records: dict[tuple[str, str], MLModelRecord] = {}
        self._lock = asyncio.Lock()

    async def save(self, record: MLModelRecord) -> None:
        async with self._lock:
            self._records[(record.symbol, record.model_name)] = record

    async def get_latest(self, symbol: str, model_name: str) -> MLModelRecord | None:
        async with self._lock:
            return self._records.get((symbol, model_name))

    async def find_all(self, symbol: str | None = None) -> list[MLModelRecord]:
        async with self._lock:
            records = list(self._records.values())
        if symbol is not None:
            records = [r for r in records if r.symbol == symbol]
        return records
