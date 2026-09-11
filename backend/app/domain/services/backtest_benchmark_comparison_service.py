"""
Domain Service: BacktestBenchmarkComparisonService

Menghitung alpha/beta strategi backtest terhadap SATU deret return
benchmark yang SUDAH diselaraskan (aligned) oleh caller -- TIDAK ADA
implementasi covariance/beta/alpha kedua di sini, seluruh kalkulasi
CAPM didelegasikan penuh ke CAPMService.analyze() yang sudah ada (lihat
app/domain/services/capm_service.py) supaya hasil benchmark comparison
backtest SELALU konsisten secara matematis dengan endpoint CAPM.

`benchmark_return` mengikuti KONVENSI YANG SAMA dengan
CAPMService.analyze() -- rata-rata return PER-PERIODE (harian, bukan
CAGR/annualized/cumulative/price-change), identik dengan
`actual_market_return` yang dihitung CAPMService secara internal untuk
menurunkan expected_return/alpha (CAPMService sendiri tidak
mengembalikan mean itu secara langsung, jadi dihitung ulang di sini
dengan rumus yang PERSIS SAMA -- np.mean(), bukan definisi baru).

Strategi return HARUS SUDAH diturunkan caller dari equity_curve backtest
yang SUDAH ADA (equity_curve = initial_capital * cumprod(1 +
strategy_returns_after_cost), lihat BacktestingService.run()) lewat
pct_change -- BUKAN kalkulasi P&L baru, murni membalikkan compounding
yang sudah dihitung BacktestingService untuk mendapatkan kembali deret
return per-periode yang sudah net-of-cost. Service ini SENGAJA hanya
menerima deret return (bukan equity_curve) supaya caller yang
menyelaraskan (index langsung untuk raw-array, ReturnSeriesService.align
berbasis tanggal untuk historical) SEBELUM memanggil compare() --
alignment strategy berbeda antara kedua jalur, jadi tidak bisa
disatukan di sini tanpa memaksakan satu asumsi alignment untuk keduanya.
"""

from dataclasses import dataclass

import numpy as np

from app.domain.services.capm_service import CAPMService

# Sama dengan _MIN_ALIGNED_OBSERVATIONS yang sudah dipakai
# AnalyzeCapmFromHistoricalDataUseCase -- di bawah ambang ini alpha/beta
# tidak bermakna secara statistik (bukan angka yang harus tetap
# dipaksakan dihitung).
MIN_ALIGNED_OBSERVATIONS = 2


@dataclass(frozen=True)
class BenchmarkComparisonResult:
    """Hasil perbandingan strategi backtest terhadap satu benchmark."""

    benchmark_return: float
    alpha: float
    beta: float


class BacktestBenchmarkComparisonService:
    """Domain service untuk menghitung alpha/beta backtest vs benchmark (reuse CAPMService)."""

    @staticmethod
    def compare(
        strategy_returns: list[float],
        benchmark_returns: list[float],
        risk_free_rate: float,
    ) -> BenchmarkComparisonResult | None:
        """
        `strategy_returns` dan `benchmark_returns` HARUS SUDAH
        diselaraskan oleh caller SEBELUM dipanggil (ReturnSeriesService.align
        berbasis tanggal untuk jalur historical, korespondensi index
        langsung untuk jalur raw-array tanpa tanggal) -- di sini hanya
        truncate defensif ke panjang minimum berdua sebagai pengaman
        terakhir, BUKAN mekanisme alignment utama.

        Mengembalikan None (BUKAN alpha/beta yang dikarang) kalau
        observasi yang selaras < MIN_ALIGNED_OBSERVATIONS.
        """
        n = min(len(strategy_returns), len(benchmark_returns))
        if n < MIN_ALIGNED_OBSERVATIONS:
            return None

        aligned_strategy_returns = strategy_returns[:n]
        aligned_benchmark_returns = benchmark_returns[:n]

        capm_result = CAPMService.analyze(
            asset_returns=aligned_strategy_returns,
            market_returns=aligned_benchmark_returns,
            risk_free_rate=risk_free_rate,
        )

        return BenchmarkComparisonResult(
            benchmark_return=float(np.mean(aligned_benchmark_returns)),
            alpha=capm_result.alpha,
            beta=capm_result.beta,
        )
