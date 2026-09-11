"""
Use Case: CheckHealthUseCase

Layer application berisi orchestration logic. Untuk health check, use case ini
sangat sederhana, tapi pola ini akan sama persis dipakai untuk use case yang jauh
lebih kompleks nanti (misalnya RunBacktestUseCase, ComputeVaRUseCase, dsb).

Prinsip: Use Case tidak tahu soal HTTP, JSON, atau FastAPI. Ia hanya menerima
input sederhana dan mengembalikan domain entity.
"""

from app.domain.entities.health import HealthStatus


class CheckHealthUseCase:
    """Use case untuk memeriksa status kesehatan service."""

    def __init__(self, service_name: str, version: str) -> None:
        self._service_name = service_name
        self._version = version

    def execute(self) -> HealthStatus:
        """Menjalankan pemeriksaan kesehatan dan mengembalikan domain entity."""
        return HealthStatus.create_healthy(
            service_name=self._service_name,
            version=self._version,
        )