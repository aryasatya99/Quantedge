"""
Presentation Schema: HealthResponseSchema

Pydantic schema ini adalah "adapter" antara domain entity (HealthStatus) dan
dunia luar (JSON response). Domain entity TIDAK pernah diekspos langsung ke API
consumer — selalu melalui schema seperti ini. Ini menjaga agar perubahan pada
domain tidak otomatis memecahkan kontrak API.
"""

from datetime import datetime

from pydantic import BaseModel, Field

from app.domain.entities.health import HealthStatus


class HealthResponseSchema(BaseModel):
    """Schema response untuk endpoint /health."""

    is_healthy: bool = Field(..., description="Status kesehatan service")
    service_name: str = Field(..., description="Nama service")
    version: str = Field(..., description="Versi aplikasi saat ini")
    checked_at: datetime = Field(..., description="Waktu pengecekan (UTC)")

    @staticmethod
    def from_entity(entity: HealthStatus) -> "HealthResponseSchema":
        """Mengonversi domain entity menjadi schema response."""
        return HealthResponseSchema(
            is_healthy=entity.is_healthy,
            service_name=entity.service_name,
            version=entity.version,
            checked_at=entity.checked_at,
        )