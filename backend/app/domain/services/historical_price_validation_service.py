"""
Domain Service: HistoricalPriceValidationService

Validasi data kualitas untuk HistoricalPriceBar -- MENOLAK data yang
mencurigakan secara eksplisit (raise InvalidPriceBarError), TIDAK
PERNAH diam-diam "memperbaiki" nilai yang salah (lihat brief task
Step 8). Satu-satunya normalisasi yang dilakukan adalah URUTAN
(sorting by date ascending) -- itu operasi deterministik murni
terhadap urutan, bukan terhadap nilai data itu sendiri.
"""

from app.domain.entities.historical_price_bar import HistoricalPriceBar
from app.domain.exceptions.domain_exceptions import InvalidPriceBarError


class HistoricalPriceValidationService:
    """Validasi & normalisasi urutan untuk daftar HistoricalPriceBar."""

    @staticmethod
    def validate_and_sort(bars: list[HistoricalPriceBar]) -> list[HistoricalPriceBar]:
        """
        Memvalidasi setiap bar, memeriksa duplikat, lalu mengembalikan
        daftar baru terurut ascending. Melempar InvalidPriceBarError pada
        pelanggaran pertama yang ditemukan.

        Duplikat/urutan dicek berdasarkan `timestamp` (presisi jam/menit)
        kalau tersedia, BUKAN `date` -- untuk interval intraday, banyak
        bar sah berbagi `date` yang sama (mis. beberapa bar 1-menit di
        hari yang sama) dan HARUS dibedakan lewat timestamp, bukan
        ditolak sebagai duplikat palsu. Bar tanpa `timestamp` (test
        fixture lama) tetap fallback ke `date`.
        """
        seen_keys: set = set()
        for bar in bars:
            HistoricalPriceValidationService._validate_single_bar(bar)
            key = bar.timestamp if bar.timestamp is not None else bar.date
            if key in seen_keys:
                raise InvalidPriceBarError(
                    f"Duplicate bar untuk {bar.symbol} pada {key}"
                )
            seen_keys.add(key)

        return sorted(
            bars, key=lambda b: b.timestamp if b.timestamp is not None else b.date
        )

    @staticmethod
    def _validate_single_bar(bar: HistoricalPriceBar) -> None:
        for field_name, value in (
            ("open", bar.open),
            ("high", bar.high),
            ("low", bar.low),
            ("close", bar.close),
        ):
            if value.is_nan() or value.is_infinite():
                raise InvalidPriceBarError(
                    f"{bar.symbol} {bar.date}: {field_name} tidak boleh NaN/Infinity"
                )
            if value <= 0:
                raise InvalidPriceBarError(
                    f"{bar.symbol} {bar.date}: {field_name} harus lebih besar dari 0 (nilai: {value})"
                )

        if bar.adjusted_close is not None:
            if bar.adjusted_close.is_nan() or bar.adjusted_close.is_infinite():
                raise InvalidPriceBarError(
                    f"{bar.symbol} {bar.date}: adjusted_close tidak boleh NaN/Infinity"
                )
            if bar.adjusted_close <= 0:
                raise InvalidPriceBarError(
                    f"{bar.symbol} {bar.date}: adjusted_close harus lebih besar dari 0"
                )

        if bar.high < bar.low:
            raise InvalidPriceBarError(
                f"{bar.symbol} {bar.date}: high ({bar.high}) tidak boleh lebih kecil dari low ({bar.low})"
            )
        if bar.high < bar.open or bar.high < bar.close:
            raise InvalidPriceBarError(
                f"{bar.symbol} {bar.date}: high harus >= open dan >= close"
            )
        if bar.low > bar.open or bar.low > bar.close:
            raise InvalidPriceBarError(
                f"{bar.symbol} {bar.date}: low harus <= open dan <= close"
            )

        if bar.volume < 0:
            raise InvalidPriceBarError(
                f"{bar.symbol} {bar.date}: volume tidak boleh negatif (nilai: {bar.volume})"
            )
