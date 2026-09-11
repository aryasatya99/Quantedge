"""
Repository Interface: EconomicCalendarRepository

Abstraksi untuk mengambil data event kalender ekonomi dari provider
eksternal, mengikuti pola yang sama dengan MarketDataRepository --
implementasi konkret (mis. provider vendor tertentu, atau layer caching
di depannya) tidak pernah bocor ke use case/domain.
"""

from abc import ABC, abstractmethod
from datetime import date

from app.domain.entities.economic_event import EconomicEvent, EventImpact


class EconomicCalendarRepository(ABC):
    """Kontrak abstrak untuk mengambil event kalender ekonomi."""

    @abstractmethod
    async def get_events(
        self,
        from_date: date,
        to_date: date,
        country: str | None = None,
        currency: str | None = None,
        impact: EventImpact | None = None,
    ) -> list[EconomicEvent]:
        """Mengambil event kalender ekonomi dalam rentang tanggal & filter tertentu."""
        raise NotImplementedError
