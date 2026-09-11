"""
Presentation Layer: Health Router

Router ini adalah satu-satunya layer yang tahu soal HTTP (FastAPI APIRouter).
Ia menerima request, memanggil use case, lalu mengonversi hasilnya ke schema
response. Tidak ada business logic di sini sama sekali.
"""

from fastapi import APIRouter

from app.application.use_cases.check_health import CheckHealthUseCase
from app.core.config import get_settings
from app.presentation.schemas.health_schema import HealthResponseSchema

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=HealthResponseSchema)
def check_health() -> HealthResponseSchema:
    """
    Endpoint untuk memeriksa apakah service backend berjalan dengan baik.

    Endpoint ini akan dipakai oleh:
    - Docker healthcheck
    - Load balancer / uptime monitor di production
    - Flutter app untuk menampilkan status koneksi backend
    """
    settings = get_settings()
    use_case = CheckHealthUseCase(
        service_name=settings.APP_NAME,
        version=settings.APP_VERSION,
    )
    health_status = use_case.execute()
    return HealthResponseSchema.from_entity(health_status)