"""
Use Case: GetEconomicCalendarUseCase

Mengorkestrasi alur pengambilan event kalender ekonomi dalam rentang
tanggal & filter tertentu. Stateless -- tidak memerlukan autentikasi
maupun database milik QuantEdge (data selalu berasal dari repository/
provider eksternal, mirip market data quote).
"""

from app.application.dto.economic_calendar_dto import (
    EconomicEventOutput,
    GetEconomicCalendarInput,
)
from app.domain.exceptions.domain_exceptions import InvalidDateRangeError
from app.domain.repositories.economic_calendar_repository import EconomicCalendarRepository


class GetEconomicCalendarUseCase:
    """Use case untuk mengambil event kalender ekonomi."""

    def __init__(self, economic_calendar_repository: EconomicCalendarRepository) -> None:
        self._repository = economic_calendar_repository

    async def execute(self, input_data: GetEconomicCalendarInput) -> list[EconomicEventOutput]:
        """Menjalankan alur pengambilan event, mengembalikan daftar event terurut waktu."""
        if input_data.from_date > input_data.to_date:
            raise InvalidDateRangeError(
                f"Tanggal awal ({input_data.from_date}) tidak boleh setelah "
                f"tanggal akhir ({input_data.to_date})"
            )

        events = await self._repository.get_events(
            from_date=input_data.from_date,
            to_date=input_data.to_date,
            country=input_data.country,
            currency=input_data.currency,
            impact=input_data.impact,
        )

        sorted_events = sorted(events, key=lambda e: e.datetime)

        return [
            EconomicEventOutput(
                id=e.id,
                event=e.event,
                country=e.country,
                currency=e.currency,
                datetime=e.datetime,
                impact=e.impact,
                previous=e.previous,
                forecast=e.forecast,
                actual=e.actual,
                unit=e.unit,
                source=e.source,
            )
            for e in sorted_events
        ]
