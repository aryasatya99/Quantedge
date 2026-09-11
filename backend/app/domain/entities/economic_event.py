"""
Domain Entity: EconomicEvent

Merepresentasikan satu event kalender ekonomi (misalnya rilis data CPI,
keputusan suku bunga bank sentral, dst) yang dapat mempengaruhi pasar.

`id` bertipe str (bukan UUID) karena identitas event berasal dari
provider data eksternal, bukan dari database kita sendiri -- entity ini
tidak pernah disimpan/dimiliki oleh QuantEdge (read-only, mirip Quote).
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class EventImpact(str, Enum):
    """Tingkat dampak event terhadap pasar."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass(frozen=True)
class EconomicEvent:
    """Merepresentasikan satu event kalender ekonomi."""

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
