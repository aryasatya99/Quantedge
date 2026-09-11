"""
Application DTOs untuk Economic Calendar Use Case
"""

from dataclasses import dataclass
from datetime import date, datetime

from app.domain.entities.economic_event import EventImpact


@dataclass(frozen=True)
class GetEconomicCalendarInput:
    """Input untuk GetEconomicCalendarUseCase."""

    from_date: date
    to_date: date
    country: str | None = None
    currency: str | None = None
    impact: EventImpact | None = None


@dataclass(frozen=True)
class EconomicEventOutput:
    """Output merepresentasikan satu event kalender ekonomi."""

    id: str
    event: str
    country: str
    currency: str
    datetime: datetime
    impact: EventImpact
    previous: float | None
    forecast: float | None
    actual: float | None
    unit: str | None
    source: str
