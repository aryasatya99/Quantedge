"""
Unit Tests: StaticEconomicCalendarProvider

Menggunakan `reference_time` tetap (bukan `datetime.now()`) supaya
deterministik terlepas dari jam berapa test ini dijalankan -- lihat
docstring StaticEconomicCalendarProvider.__init__ untuk penjelasan
kenapa parameter ini ada (beberapa event "hari ini" dalam dataset
punya jam yang bisa jadi sudah lewat ATAU belum tergantung waktu
sungguhan, mis. event jam 08:30 UTC vs jam 14:30 UTC pada hari yang
sama -- tanpa reference_time tetap, klasifikasi past/future untuk
event semacam itu berubah-ubah tergantung kapan test dijalankan).
"""

from datetime import datetime, timedelta, timezone

from app.domain.entities.economic_event import EventImpact
from app.infrastructure.economic_calendar.static_economic_calendar_provider import (
    StaticEconomicCalendarProvider,
)

# Noon UTC dipilih dengan sengaja: berada DI ANTARA jam event "hari
# ini" yang paling awal (gb-gdp-today 08:30, us-cpi-today 10:00 --
# HARUS diklasifikasikan past) dan yang paling akhir (eu-ecb-today
# 14:30 -- HARUS diklasifikasikan future). Ini memastikan test
# benar-benar menguji kedua cabang (past & future) pada boundary yang
# sebelumnya flaky, bukan cuma kebetulan lolos.
REFERENCE_TIME = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)
TODAY = REFERENCE_TIME.date()


class TestStaticEconomicCalendarProvider:
    async def test_returns_events_within_wide_date_range(self):
        provider = StaticEconomicCalendarProvider(reference_time=REFERENCE_TIME)

        results = await provider.get_events(
            from_date=TODAY - timedelta(days=5), to_date=TODAY + timedelta(days=15)
        )

        assert len(results) > 0

    async def test_returns_empty_for_date_range_with_no_events(self):
        provider = StaticEconomicCalendarProvider(reference_time=REFERENCE_TIME)

        results = await provider.get_events(
            from_date=TODAY + timedelta(days=365), to_date=TODAY + timedelta(days=370)
        )

        assert results == []

    async def test_filters_by_impact(self):
        provider = StaticEconomicCalendarProvider(reference_time=REFERENCE_TIME)

        results = await provider.get_events(
            from_date=TODAY - timedelta(days=5),
            to_date=TODAY + timedelta(days=15),
            impact=EventImpact.HIGH,
        )

        assert len(results) > 0
        assert all(e.impact == EventImpact.HIGH for e in results)

    async def test_filters_by_country_case_insensitive(self):
        provider = StaticEconomicCalendarProvider(reference_time=REFERENCE_TIME)

        results = await provider.get_events(
            from_date=TODAY - timedelta(days=5), to_date=TODAY + timedelta(days=15), country="us"
        )

        assert len(results) > 0
        assert all(e.country.upper() == "US" for e in results)

    async def test_past_events_have_actual_filled_future_events_do_not(self):
        provider = StaticEconomicCalendarProvider(reference_time=REFERENCE_TIME)

        results = await provider.get_events(
            from_date=TODAY - timedelta(days=5), to_date=TODAY + timedelta(days=15)
        )

        for event in results:
            if event.datetime < REFERENCE_TIME:
                assert event.actual is not None, f"Past event {event.id} should have actual filled"
            else:
                assert event.actual is None, f"Future event {event.id} must not fabricate actual"

    async def test_classification_is_stable_across_repeated_runs(self):
        """Membuktikan hasilnya deterministik -- bukan cuma lolos sekali karena kebetulan waktu."""
        provider = StaticEconomicCalendarProvider(reference_time=REFERENCE_TIME)

        first_run = await provider.get_events(
            from_date=TODAY - timedelta(days=5), to_date=TODAY + timedelta(days=15)
        )
        second_run = await provider.get_events(
            from_date=TODAY - timedelta(days=5), to_date=TODAY + timedelta(days=15)
        )

        assert [(e.id, e.actual) for e in first_run] == [(e.id, e.actual) for e in second_run]

    async def test_default_reference_time_uses_real_wall_clock(self):
        """Tanpa reference_time eksplisit, provider tetap pakai datetime.now() sungguhan (perilaku produksi)."""
        before = datetime.now(timezone.utc)
        provider = StaticEconomicCalendarProvider()
        after = datetime.now(timezone.utc)

        assert before <= provider._reference_time <= after
