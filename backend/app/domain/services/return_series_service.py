"""
Domain Service: ReturnSeriesService

Kalkulasi return (simple & log) dari deret harga historis. Reusable
oleh Factor Model, CAPM, Fama-French, Risk Analytics, Reports, dan
Backtesting -- SATU implementasi, bukan duplikasi per fitur.

PENTING: tanggal yang hilang (missing observation) TIDAK PERNAH
diperlakukan sebagai return nol -- pemanggil bertanggung jawab
menyediakan deret harga yang sudah bersih/terurut (lihat
HistoricalPriceValidationService). Return pertama selalu dibuang
(tidak ada harga sebelumnya untuk dibandingkan), BUKAN diisi 0.
"""

import math
from datetime import date as date_type
from enum import Enum

from app.domain.entities.historical_price_bar import HistoricalPriceBar
from app.domain.exceptions.domain_exceptions import InvalidPriceSeriesError

_MIN_PRICES_FOR_RETURNS = 2


class ReturnType(str, Enum):
    """Jenis kalkulasi return yang didukung."""

    SIMPLE = "SIMPLE"
    LOG = "LOG"


class PriceField(str, Enum):
    """Field harga yang dipakai sebagai basis kalkulasi return."""

    CLOSE = "CLOSE"
    ADJUSTED_CLOSE = "ADJUSTED_CLOSE"


class ReturnSeriesService:
    """Kalkulasi return (simple/log) dari deret harga atau HistoricalPriceBar."""

    @staticmethod
    def simple_returns(prices: list[float]) -> list[float]:
        """(price_t / price_t-1) - 1 untuk setiap t > 0. Panjang hasil = len(prices) - 1."""
        ReturnSeriesService._validate_prices(prices)
        return [prices[i] / prices[i - 1] - 1 for i in range(1, len(prices))]

    @staticmethod
    def log_returns(prices: list[float]) -> list[float]:
        """ln(price_t / price_t-1) untuk setiap t > 0. Menolak harga <= 0 (log tidak terdefinisi)."""
        ReturnSeriesService._validate_prices(prices)
        for price in prices:
            if price <= 0:
                raise InvalidPriceSeriesError(
                    f"Log return membutuhkan harga > 0, ditemukan: {price}"
                )
        return [math.log(prices[i] / prices[i - 1]) for i in range(1, len(prices))]

    @staticmethod
    def from_bars(
        bars: list[HistoricalPriceBar],
        return_type: ReturnType,
        price_field: PriceField = PriceField.CLOSE,
    ) -> list[float]:
        """
        Mengekstrak deret harga dari bar (HARUS sudah terurut ascending
        by date -- lihat HistoricalPriceValidationService.validate_and_sort),
        lalu menghitung return. `price_field=ADJUSTED_CLOSE` akan
        MELEMPAR error jika ada bar tanpa adjusted_close -- TIDAK
        PERNAH diam-diam jatuh balik ke close (lihat brief task Step 3).
        """
        prices = ReturnSeriesService._extract_prices(bars, price_field)
        if return_type == ReturnType.SIMPLE:
            return ReturnSeriesService.simple_returns(prices)
        return ReturnSeriesService.log_returns(prices)

    @staticmethod
    def _extract_prices(bars: list[HistoricalPriceBar], price_field: PriceField) -> list[float]:
        if price_field == PriceField.CLOSE:
            return [float(b.close) for b in bars]

        prices = []
        for bar in bars:
            if bar.adjusted_close is None:
                raise InvalidPriceSeriesError(
                    f"{bar.symbol} {bar.date}: adjusted_close tidak tersedia -- tidak akan "
                    "disubstitusi dengan close secara diam-diam"
                )
            prices.append(float(bar.adjusted_close))
        return prices

    @staticmethod
    def align(
        dates_a: list[date_type],
        returns_a: list[float],
        dates_b: list[date_type],
        returns_b: list[float],
    ) -> tuple[list[float], list[float]]:
        """
        Menyelaraskan dua deret return berdasarkan tanggal yang
        SUNGGUH-SUNGGUH ada di KEDUA deret (irisan/intersection) --
        dipakai untuk CAPM/Fama-French saat asset & benchmark diambil
        dari symbol yang berbeda (mis. hari libur bursa yang berbeda
        antar pasar).

        TIDAK PERNAH:
        - memperlakukan tanggal yang hilang sebagai return nol
        - forward-fill return dari hari sebelumnya
        - interpolasi

        Hasil terurut ascending by date. Tanggal yang hanya ada di
        salah satu deret (tidak overlap) dibuang begitu saja dari
        kedua sisi.
        """
        map_a = dict(zip(dates_a, returns_a))
        map_b = dict(zip(dates_b, returns_b))

        common_dates = sorted(set(map_a.keys()) & set(map_b.keys()))

        aligned_a = [map_a[d] for d in common_dates]
        aligned_b = [map_b[d] for d in common_dates]
        return aligned_a, aligned_b

    @staticmethod
    def align_many(
        series: list[tuple[list[date_type], list[float]]],
    ) -> list[list[float]]:
        """
        Generalisasi N-ary dari `align()` di atas -- dipakai untuk
        Portfolio Optimization/Efficient Frontier/Portfolio Metrics
        historical (>2 symbol), SAMA PERSIS prinsipnya dengan `align()`
        (irisan tanggal murni, TIDAK PERNAH forward-fill/interpolasi/
        memperlakukan tanggal hilang sebagai return nol) -- HANYA
        digeneralisasi dari 2 ke N deret. `align()` itu sendiri TIDAK
        diubah (tetap dipakai apa adanya oleh CAPM/Fama-French).

        Input: list of (dates, returns) per symbol, urutan SAMA dengan
        urutan symbol yang diminta caller.

        Output: returns_matrix -- baris=tanggal irisan (ascending),
        kolom=symbol (urutan sama dengan input) -- format yang SUDAH
        diharapkan PortfolioOptimizationService/PortfolioMathService
        (returns_matrix: list[list[float]]).
        """
        if not series:
            return []

        maps = [dict(zip(dates, returns)) for dates, returns in series]
        common_dates = sorted(set.intersection(*(set(m.keys()) for m in maps)))

        return [[m[d] for m in maps] for d in common_dates]

    @staticmethod
    def align_many_with_dates(
        series: list[tuple[list[date_type], list[float]]],
    ) -> tuple[list[date_type], list[list[float]]]:
        """
        SAMA PERSIS dengan `align_many()` di atas (irisan tanggal murni,
        TIDAK PERNAH forward-fill/interpolasi/memperlakukan tanggal
        hilang sebagai return nol) -- bedanya method ini JUGA
        mengembalikan daftar tanggal irisan (ascending), yang dibuang
        oleh `align_many()`. Dibutuhkan oleh konsumen yang perlu tahu
        TANGGAL setiap baris returns_matrix (mis. Portfolio
        Rebalancing -- Milestone 20, yang butuh tanggal untuk deteksi
        batas periode kalender bulanan/kuartalan/tahunan), BUKAN hanya
        Portfolio Optimization/Efficient Frontier/Portfolio Metrics
        yang sudah ada (yang HANYA butuh matriks numerik). `align_many()`
        itu sendiri TIDAK diubah (tetap dipakai apa adanya oleh
        konsumen existing).
        """
        if not series:
            return [], []

        maps = [dict(zip(dates, returns)) for dates, returns in series]
        common_dates = sorted(set.intersection(*(set(m.keys()) for m in maps)))

        return common_dates, [[m[d] for m in maps] for d in common_dates]

    @staticmethod
    def _validate_prices(prices: list[float]) -> None:
        if len(prices) < _MIN_PRICES_FOR_RETURNS:
            raise InvalidPriceSeriesError(
                f"Minimal {_MIN_PRICES_FOR_RETURNS} titik harga dibutuhkan untuk menghitung return"
            )
