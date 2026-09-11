"""
Presentation Schemas: Economic Calendar Response
"""

from datetime import datetime

from pydantic import BaseModel


class EconomicEventResponseSchema(BaseModel):
    """Response merepresentasikan satu event kalender ekonomi."""

    id: str
    event: str
    country: str
    currency: str
    datetime: datetime
    impact: str
    previous: float | None
    forecast: float | None
    actual: float | None
    unit: str | None
    source: str
