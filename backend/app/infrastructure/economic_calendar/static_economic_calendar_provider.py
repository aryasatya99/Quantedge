"""
Infrastructure Implementation: StaticEconomicCalendarProvider

Implementasi konkret dari EconomicCalendarRepository berbasis dataset
statis (bukan memanggil vendor eksternal sungguhan).

KETERBATASAN YANG DISENGAJA: QuantEdge saat ini tidak berlangganan
provider kalender ekonomi mana pun (tidak seperti Finnhub untuk quote
harga) -- membangun client untuk vendor tertentu (Trading Economics,
FXStreet, dst) tanpa API key/kontrak nyata untuk diuji hanya akan
menebak bentuk response mereka, yang berisiko salah dan menyesatkan.

Kelas ini menyediakan dataset event kalender ekonomi yang REALISTIS
(nama event, negara, mata uang, tipe dampak sesuai kalender ekonomi
sungguhan) tapi POSISI WAKTUNYA dihitung relatif terhadap "sekarang"
supaya filter Today/This Week/Next Week tetap masuk akal kapan pun
kode ini dijalankan. Field `actual` diisi HANYA untuk event yang
waktunya sudah lewat (event yang belum terjadi selalu None/N/A) --
tidak pernah memalsukan data yang belum ada.

CATATAN DETERMINISME: constructor menerima `reference_time` opsional
(default `datetime.now(timezone.utc)`, PERILAKU PRODUKSI TIDAK
BERUBAH). Untuk event "hari ini" yang jamnya bisa saja sudah lewat
ATAU belum tergantung kapan kode ini dijalankan (mis. event jam 08:30
UTC vs event jam 14:30 UTC pada tanggal yang sama), status `actual`
dihitung dengan membandingkan jadwal event terhadap `reference_time`
tersebut -- BUKAN di-hardcode None -- supaya kontrak "actual terisi
HANYA untuk event yang sudah lewat" benar-benar konsisten kapan pun
dijalankan, dan supaya test bisa menyuntikkan reference_time tetap
untuk hasil yang deterministik.

Untuk mengganti dengan provider sungguhan di masa depan: cukup buat
implementasi EconomicCalendarRepository baru (mengikuti pola
FinnhubMarketDataRepository) dan ganti di
economic_calendar_dependencies.py -- use case & router tidak perlu
disentuh sama sekali.
"""

from datetime import date, datetime, timedelta, timezone

from app.domain.entities.economic_event import EconomicEvent, EventImpact
from app.domain.repositories.economic_calendar_repository import EconomicCalendarRepository

_SOURCE_LABEL = "QuantEdge Static Calendar (demo dataset)"


class StaticEconomicCalendarProvider(EconomicCalendarRepository):
    """Implementasi EconomicCalendarRepository berbasis dataset statis/demo."""

    def __init__(self, reference_time: datetime | None = None) -> None:
        """
        `reference_time`: titik waktu "sekarang" yang dipakai untuk
        memposisikan seluruh dataset & menentukan status past/future.
        Default None -> `datetime.now(timezone.utc)` (perilaku produksi
        yang sudah ada, tidak berubah). Parameter ini HANYA dipakai
        test untuk hasil yang deterministik -- lihat docstring modul.
        """
        self._reference_time = reference_time or datetime.now(timezone.utc)

    async def get_events(
        self,
        from_date: date,
        to_date: date,
        country: str | None = None,
        currency: str | None = None,
        impact: EventImpact | None = None,
    ) -> list[EconomicEvent]:
        """Mengambil event dari dataset statis, difilter sesuai parameter."""
        all_events = self._generate_events()

        filtered = [
            e
            for e in all_events
            if from_date <= e.datetime.date() <= to_date
            and (country is None or e.country.upper() == country.upper())
            and (currency is None or e.currency.upper() == currency.upper())
            and (impact is None or e.impact == impact)
        ]
        return filtered

    def _generate_events(self) -> list[EconomicEvent]:
        """
        Menghasilkan dataset event relatif terhadap tanggal & waktu
        `self._reference_time`.

        Beberapa event diposisikan di masa lalu (actual terisi) dan
        beberapa di masa depan (actual = None, hanya forecast/previous)
        untuk merefleksikan siklus rilis data ekonomi yang sesungguhnya.

        Event dengan offset hari NEGATIF selalu di masa lalu, dan
        offset hari POSITIF (>= 1) selalu di masa depan relatif
        terhadap reference_time -- actual-nya aman di-hardcode. Event
        offset hari 0 ("hari ini") AMBIGU: jamnya bisa saja sudah lewat
        atau belum tergantung reference_time, jadi actual-nya dihitung
        via `actual_if_past()`, BUKAN di-hardcode None.
        """
        now = self._reference_time
        today_9am = now.replace(hour=9, minute=0, second=0, microsecond=0)

        def at(days_offset: int, hour: int, minute: int = 0) -> datetime:
            return (today_9am + timedelta(days=days_offset)).replace(hour=hour, minute=minute)

        def actual_if_past(event_datetime: datetime, value: float) -> float | None:
            """Mengisi `value` HANYA jika event_datetime sudah lewat relatif terhadap `now`."""
            return value if event_datetime < now else None

        events = [
            EconomicEvent(
                id="us-nfp-past",
                event="Non-Farm Payrolls",
                country="US",
                currency="USD",
                datetime=at(-2, 13, 30),
                impact=EventImpact.HIGH,
                previous=206.0,
                forecast=180.0,
                actual=187.0,
                unit="K",
                source=_SOURCE_LABEL,
            ),
            EconomicEvent(
                id="eu-cpi-past",
                event="CPI Flash Estimate y/y",
                country="EU",
                currency="EUR",
                datetime=at(-1, 10, 0),
                impact=EventImpact.MEDIUM,
                previous=2.6,
                forecast=2.5,
                actual=2.4,
                unit="%",
                source=_SOURCE_LABEL,
            ),
            EconomicEvent(
                id="us-cpi-today",
                event="CPI y/y",
                country="US",
                currency="USD",
                datetime=at(0, 10, 0),
                impact=EventImpact.HIGH,
                previous=3.1,
                forecast=3.0,
                actual=actual_if_past(at(0, 10, 0), 2.9),
                unit="%",
                source=_SOURCE_LABEL,
            ),
            EconomicEvent(
                id="eu-ecb-today",
                event="ECB Interest Rate Decision",
                country="EU",
                currency="EUR",
                datetime=at(0, 14, 30),
                impact=EventImpact.HIGH,
                previous=4.25,
                forecast=4.25,
                actual=actual_if_past(at(0, 14, 30), 4.25),
                unit="%",
                source=_SOURCE_LABEL,
            ),
            EconomicEvent(
                id="gb-gdp-today",
                event="GDP m/m",
                country="GB",
                currency="GBP",
                datetime=at(0, 8, 30),
                impact=EventImpact.LOW,
                previous=0.2,
                forecast=0.1,
                actual=actual_if_past(at(0, 8, 30), 0.15),
                unit="%",
                source=_SOURCE_LABEL,
            ),
            EconomicEvent(
                id="us-retail-sales",
                event="Retail Sales m/m",
                country="US",
                currency="USD",
                datetime=at(2, 13, 30),
                impact=EventImpact.MEDIUM,
                previous=0.4,
                forecast=0.3,
                actual=None,
                unit="%",
                source=_SOURCE_LABEL,
            ),
            EconomicEvent(
                id="jp-boj-rate",
                event="BoJ Interest Rate Decision",
                country="JP",
                currency="JPY",
                datetime=at(4, 3, 0),
                impact=EventImpact.HIGH,
                previous=0.25,
                forecast=0.25,
                actual=None,
                unit="%",
                source=_SOURCE_LABEL,
            ),
            EconomicEvent(
                id="us-fomc-minutes",
                event="FOMC Meeting Minutes",
                country="US",
                currency="USD",
                datetime=at(6, 19, 0),
                impact=EventImpact.MEDIUM,
                previous=None,
                forecast=None,
                actual=None,
                unit=None,
                source=_SOURCE_LABEL,
            ),
            EconomicEvent(
                id="au-employment",
                event="Employment Change",
                country="AU",
                currency="AUD",
                datetime=at(8, 1, 30),
                impact=EventImpact.MEDIUM,
                previous=32.2,
                forecast=20.0,
                actual=None,
                unit="K",
                source=_SOURCE_LABEL,
            ),
            EconomicEvent(
                id="ca-jobless-claims",
                event="Jobless Claims",
                country="CA",
                currency="CAD",
                datetime=at(9, 13, 30),
                impact=EventImpact.LOW,
                previous=225.0,
                forecast=220.0,
                actual=None,
                unit="K",
                source=_SOURCE_LABEL,
            ),
            EconomicEvent(
                id="us-pmi-next-week",
                event="Manufacturing PMI",
                country="US",
                currency="USD",
                datetime=at(10, 14, 45),
                impact=EventImpact.MEDIUM,
                previous=48.5,
                forecast=48.9,
                actual=None,
                unit=None,
                source=_SOURCE_LABEL,
            ),
        ]
        return events
