"""
Fake Repository: FakeEconomicCalendarRepository

Implementasi in-memory dari EconomicCalendarRepository untuk testing,
mendukung penyisipan event manual (`add_event`) dan simulasi error
provider (`fail_with`) -- dipakai untuk membuktikan router menerjemahkan
EconomicCalendarProviderError menjadi HTTP 502 tanpa membocorkan detail
internal.
"""

from datetime import date

from app.domain.entities.economic_event import EconomicEvent, EventImpact
from app.domain.exceptions.domain_exceptions import EconomicCalendarProviderError
from app.domain.repositories.economic_calendar_repository import EconomicCalendarRepository


class FakeEconomicCalendarRepository(EconomicCalendarRepository):
    """Implementasi in-memory EconomicCalendarRepository, khusus untuk testing."""

    def __init__(self) -> None:
        self._events: list[EconomicEvent] = []
        self._should_fail = False

    def add_event(self, event: EconomicEvent) -> None:
        self._events.append(event)

    def fail_with_provider_error(self) -> None:
        """Simulasikan provider eksternal gagal (mis. timeout/HTTP error)."""
        self._should_fail = True

    async def get_events(
        self,
        from_date: date,
        to_date: date,
        country: str | None = None,
        currency: str | None = None,
        impact: EventImpact | None = None,
    ) -> list[EconomicEvent]:
        if self._should_fail:
            raise EconomicCalendarProviderError("Simulated provider failure")

        return [
            e
            for e in self._events
            if from_date <= e.datetime.date() <= to_date
            and (country is None or e.country.upper() == country.upper())
            and (currency is None or e.currency.upper() == currency.upper())
            and (impact is None or e.impact == impact)
        ]
