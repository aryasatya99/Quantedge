"""
Unit Tests: GetEconomicCalendarUseCase
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.application.dto.economic_calendar_dto import GetEconomicCalendarInput
from app.application.use_cases.get_economic_calendar import GetEconomicCalendarUseCase
from app.domain.entities.economic_event import EconomicEvent, EventImpact
from app.domain.exceptions.domain_exceptions import EconomicCalendarProviderError, InvalidDateRangeError
from tests.fakes.fake_economic_calendar_repository import FakeEconomicCalendarRepository

TODAY = datetime.now(timezone.utc).date()


@pytest.fixture
def repository() -> FakeEconomicCalendarRepository:
    return FakeEconomicCalendarRepository()


@pytest.fixture
def use_case(repository) -> GetEconomicCalendarUseCase:
    return GetEconomicCalendarUseCase(repository)


def _make_event(
    id: str = "evt-1",
    event: str = "CPI y/y",
    country: str = "US",
    currency: str = "USD",
    days_offset: int = 0,
    hour: int = 10,
    impact: EventImpact = EventImpact.HIGH,
    previous: float | None = 3.1,
    forecast: float | None = 3.0,
    actual: float | None = None,
) -> EconomicEvent:
    dt = datetime.now(timezone.utc).replace(hour=hour, minute=0, second=0, microsecond=0)
    dt = dt + timedelta(days=days_offset)
    return EconomicEvent(
        id=id,
        event=event,
        country=country,
        currency=currency,
        datetime=dt,
        impact=impact,
        previous=previous,
        forecast=forecast,
        actual=actual,
        unit="%",
        source="Test Source",
    )


class TestGetEconomicCalendarSuccess:
    async def test_successful_fetch_returns_events(self, use_case, repository):
        repository.add_event(_make_event(id="evt-1"))
        repository.add_event(_make_event(id="evt-2", event="NFP", hour=13))

        results = await use_case.execute(
            GetEconomicCalendarInput(from_date=TODAY, to_date=TODAY)
        )

        assert len(results) == 2
        assert {r.id for r in results} == {"evt-1", "evt-2"}

    async def test_results_are_sorted_by_datetime(self, use_case, repository):
        repository.add_event(_make_event(id="later", hour=20))
        repository.add_event(_make_event(id="earlier", hour=5))

        results = await use_case.execute(
            GetEconomicCalendarInput(from_date=TODAY, to_date=TODAY)
        )

        assert [r.id for r in results] == ["earlier", "later"]

    async def test_empty_result_when_no_events_in_range(self, use_case, repository):
        repository.add_event(_make_event(id="evt-1", days_offset=30))

        results = await use_case.execute(
            GetEconomicCalendarInput(from_date=TODAY, to_date=TODAY)
        )

        assert results == []

    async def test_actual_is_none_for_future_event(self, use_case, repository):
        repository.add_event(_make_event(id="evt-1", actual=None))

        results = await use_case.execute(
            GetEconomicCalendarInput(from_date=TODAY, to_date=TODAY)
        )

        assert results[0].actual is None


class TestGetEconomicCalendarFiltering:
    async def test_date_range_filtering(self, use_case, repository):
        repository.add_event(_make_event(id="in-range", days_offset=2))
        repository.add_event(_make_event(id="out-of-range", days_offset=10))

        results = await use_case.execute(
            GetEconomicCalendarInput(from_date=TODAY, to_date=TODAY + timedelta(days=5))
        )

        assert [r.id for r in results] == ["in-range"]

    async def test_impact_filtering(self, use_case, repository):
        repository.add_event(_make_event(id="high", impact=EventImpact.HIGH))
        repository.add_event(_make_event(id="low", impact=EventImpact.LOW))

        results = await use_case.execute(
            GetEconomicCalendarInput(from_date=TODAY, to_date=TODAY, impact=EventImpact.HIGH)
        )

        assert [r.id for r in results] == ["high"]

    async def test_country_filtering(self, use_case, repository):
        repository.add_event(_make_event(id="us-event", country="US"))
        repository.add_event(_make_event(id="eu-event", country="EU"))

        results = await use_case.execute(
            GetEconomicCalendarInput(from_date=TODAY, to_date=TODAY, country="EU")
        )

        assert [r.id for r in results] == ["eu-event"]

    async def test_currency_filtering(self, use_case, repository):
        repository.add_event(_make_event(id="usd-event", currency="USD"))
        repository.add_event(_make_event(id="eur-event", currency="EUR"))

        results = await use_case.execute(
            GetEconomicCalendarInput(from_date=TODAY, to_date=TODAY, currency="EUR")
        )

        assert [r.id for r in results] == ["eur-event"]

    async def test_combined_filters(self, use_case, repository):
        repository.add_event(
            _make_event(id="match", country="US", currency="USD", impact=EventImpact.HIGH)
        )
        repository.add_event(
            _make_event(id="wrong-impact", country="US", currency="USD", impact=EventImpact.LOW)
        )

        results = await use_case.execute(
            GetEconomicCalendarInput(
                from_date=TODAY,
                to_date=TODAY,
                country="US",
                currency="USD",
                impact=EventImpact.HIGH,
            )
        )

        assert [r.id for r in results] == ["match"]


class TestGetEconomicCalendarValidation:
    async def test_invalid_date_range_raises_error(self, use_case):
        with pytest.raises(InvalidDateRangeError):
            await use_case.execute(
                GetEconomicCalendarInput(from_date=TODAY, to_date=TODAY - timedelta(days=1))
            )


class TestGetEconomicCalendarProviderError:
    async def test_provider_error_propagates(self, use_case, repository):
        repository.fail_with_provider_error()

        with pytest.raises(EconomicCalendarProviderError):
            await use_case.execute(GetEconomicCalendarInput(from_date=TODAY, to_date=TODAY))
