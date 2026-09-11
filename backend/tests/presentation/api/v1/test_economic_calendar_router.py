"""
Integration Tests: Economic Calendar Router

Menguji endpoint HTTP end-to-end lewat FastAPI TestClient, dengan
dependency use case di-override memakai FakeEconomicCalendarRepository
in-memory -- TANPA memerlukan Redis/provider eksternal sungguhan.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.get_economic_calendar import GetEconomicCalendarUseCase
from app.domain.entities.economic_event import EconomicEvent, EventImpact
from app.main import app
from app.presentation.dependencies.economic_calendar_dependencies import (
    get_economic_calendar_use_case,
)
from tests.fakes.fake_economic_calendar_repository import FakeEconomicCalendarRepository

TODAY = datetime.now(timezone.utc).date()


@pytest.fixture
def repository() -> FakeEconomicCalendarRepository:
    return FakeEconomicCalendarRepository()


@pytest.fixture
def client(repository):
    app.dependency_overrides[get_economic_calendar_use_case] = lambda: GetEconomicCalendarUseCase(
        repository
    )

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def _make_event(
    id: str = "evt-1",
    country: str = "US",
    currency: str = "USD",
    impact: EventImpact = EventImpact.HIGH,
    hour: int = 10,
) -> EconomicEvent:
    dt = datetime.now(timezone.utc).replace(hour=hour, minute=0, second=0, microsecond=0)
    return EconomicEvent(
        id=id,
        event="CPI y/y",
        country=country,
        currency=currency,
        datetime=dt,
        impact=impact,
        previous=3.1,
        forecast=3.0,
        actual=None,
        unit="%",
        source="Test Source",
    )


class TestEconomicCalendarSuccessfulFetch:
    def test_returns_200_with_events(self, client, repository):
        repository.add_event(_make_event())

        response = client.get(
            f"/api/v1/economic-calendar?from={TODAY.isoformat()}&to={TODAY.isoformat()}"
        )

        assert response.status_code == 200
        body = response.json()
        assert len(body) == 1
        assert body[0]["id"] == "evt-1"

    def test_response_serialization_matches_schema(self, client, repository):
        repository.add_event(_make_event())

        response = client.get(
            f"/api/v1/economic-calendar?from={TODAY.isoformat()}&to={TODAY.isoformat()}"
        )

        body = response.json()[0]
        assert set(body.keys()) == {
            "id", "event", "country", "currency", "datetime", "impact",
            "previous", "forecast", "actual", "unit", "source",
        }
        assert body["impact"] == "HIGH"
        assert body["actual"] is None

    def test_returns_empty_list_when_no_events(self, client, repository):
        response = client.get(
            f"/api/v1/economic-calendar?from={TODAY.isoformat()}&to={TODAY.isoformat()}"
        )

        assert response.status_code == 200
        assert response.json() == []


class TestEconomicCalendarFiltering:
    def test_filters_by_date_range(self, client, repository):
        repository.add_event(_make_event(id="in-range"))
        far_future_dt = datetime.now(timezone.utc) + timedelta(days=30)
        repository.add_event(
            EconomicEvent(
                id="out-of-range", event="Future Event", country="US", currency="USD",
                datetime=far_future_dt, impact=EventImpact.LOW, previous=None,
                forecast=None, actual=None, unit=None, source="Test",
            )
        )

        response = client.get(
            f"/api/v1/economic-calendar?from={TODAY.isoformat()}&to={TODAY.isoformat()}"
        )

        ids = [e["id"] for e in response.json()]
        assert ids == ["in-range"]

    def test_filters_by_impact(self, client, repository):
        repository.add_event(_make_event(id="high", impact=EventImpact.HIGH))
        repository.add_event(_make_event(id="low", impact=EventImpact.LOW))

        response = client.get(
            f"/api/v1/economic-calendar?from={TODAY.isoformat()}&to={TODAY.isoformat()}&impact=HIGH"
        )

        ids = [e["id"] for e in response.json()]
        assert ids == ["high"]

    def test_filters_by_country(self, client, repository):
        repository.add_event(_make_event(id="us-event", country="US"))
        repository.add_event(_make_event(id="eu-event", country="EU"))

        response = client.get(
            f"/api/v1/economic-calendar?from={TODAY.isoformat()}&to={TODAY.isoformat()}&country=EU"
        )

        ids = [e["id"] for e in response.json()]
        assert ids == ["eu-event"]

    def test_filters_by_currency(self, client, repository):
        repository.add_event(_make_event(id="usd-event", currency="USD"))
        repository.add_event(_make_event(id="eur-event", currency="EUR"))

        response = client.get(
            f"/api/v1/economic-calendar?from={TODAY.isoformat()}&to={TODAY.isoformat()}&currency=EUR"
        )

        ids = [e["id"] for e in response.json()]
        assert ids == ["eur-event"]


class TestEconomicCalendarInvalidInput:
    def test_missing_required_params_returns_422(self, client):
        response = client.get("/api/v1/economic-calendar")

        assert response.status_code == 422

    def test_malformed_date_returns_422(self, client):
        response = client.get("/api/v1/economic-calendar?from=not-a-date&to=2026-08-17")

        assert response.status_code == 422

    def test_invalid_impact_value_returns_422(self, client):
        response = client.get(
            f"/api/v1/economic-calendar?from={TODAY.isoformat()}&to={TODAY.isoformat()}&impact=CRITICAL"
        )

        assert response.status_code == 422

    def test_from_after_to_returns_400(self, client):
        yesterday = (TODAY - timedelta(days=1)).isoformat()

        response = client.get(
            f"/api/v1/economic-calendar?from={TODAY.isoformat()}&to={yesterday}"
        )

        assert response.status_code == 400


class TestEconomicCalendarProviderError:
    def test_provider_error_returns_502_without_leaking_internals(self, client, repository):
        repository.fail_with_provider_error()

        response = client.get(
            f"/api/v1/economic-calendar?from={TODAY.isoformat()}&to={TODAY.isoformat()}"
        )

        assert response.status_code == 502
        body = response.json()
        assert isinstance(body["detail"], str)
        assert "Traceback" not in body["detail"]
        assert "File \"" not in body["detail"]
