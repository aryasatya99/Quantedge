"""
Domain Entity: HealthStatus

Entity ini merepresentasikan status kesehatan sistem secara murni (plain Python),
tanpa bergantung pada framework apapun (bukan Pydantic, bukan FastAPI).
Ini adalah prinsip inti Clean Architecture: domain layer harus independen dari
detail teknis di layer luar.
"""

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class HealthStatus:
    """Merepresentasikan kondisi kesehatan aplikasi pada satu titik waktu."""

    is_healthy: bool
    service_name: str
    version: str
    checked_at: datetime

    @staticmethod
    def create_healthy(service_name: str, version: str) -> "HealthStatus":
        """Factory method untuk membuat status sehat dengan timestamp saat ini."""
        return HealthStatus(
            is_healthy=True,
            service_name=service_name,
            version=version,
            checked_at=datetime.now(timezone.utc),
        )