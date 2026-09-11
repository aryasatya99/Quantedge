"""
Domain Service: RiskAnalyticsService

Mengimplementasikan Value at Risk (VaR) dengan dua metode:
1. Historical VaR: menggunakan distribusi empiris return historis
   secara langsung (non-parametrik, tidak berasumsi bentuk distribusi).
2. Parametric VaR (Variance-Covariance): berasumsi return mengikuti
   distribusi normal, dihitung dari mean dan standar deviasi.

VaR dinyatakan sebagai kerugian POSITIF (misal VaR 95% = 0.05 berarti
potensi rugi 5% dari nilai portfolio), mengikuti konvensi umum industri
meskipun secara matematis representasinya adalah persentil kiri (negatif)
dari distribusi return.
"""

import numpy as np
from scipy.stats import norm


class RiskAnalyticsService:
    """Domain service untuk kalkulasi Value at Risk dari data return historis."""

    @staticmethod
    def historical_var(returns: list[float], confidence_level: float = 0.95) -> float:
        """
        Menghitung Historical VaR: persentil ke-(1-confidence_level) dari
        distribusi return historis, tanpa asumsi bentuk distribusi apapun.

        Contoh: confidence_level=0.95 berarti kita ambil persentil ke-5
        dari return historis -- nilai ini merepresentasikan kerugian yang
        HANYA akan dilampaui 5% dari waktu (berdasarkan data historis).
        """
        returns_array = np.array(returns)
        percentile = (1 - confidence_level) * 100
        var_return = np.percentile(returns_array, percentile)
        return abs(min(var_return, 0.0))

    @staticmethod
    def parametric_var(returns: list[float], confidence_level: float = 0.95) -> float:
        """
        Menghitung Parametric VaR (Variance-Covariance method), berasumsi
        return mengikuti distribusi normal N(mean, std).

        Rumus: VaR = -(mean + z_score * std), di mana z_score adalah
        titik persentil distribusi normal standar untuk confidence_level
        yang diminta (misal z = -1.645 untuk 95%).
        """
        returns_array = np.array(returns)
        mean = np.mean(returns_array)
        std = np.std(returns_array, ddof=1)

        z_score = norm.ppf(1 - confidence_level)
        var_return = mean + z_score * std
        return abs(min(var_return, 0.0))

    @staticmethod
    def scale_var_to_horizon(daily_var: float, horizon_days: int) -> float:
        """
        Menskalakan VaR harian ke horizon waktu lain menggunakan aturan
        akar-kuadrat-waktu (square root of time rule): VaR_t = VaR_1 * sqrt(t).

        Ini asumsi standar yang berlaku jika return diasumsikan i.i.d
        (independent and identically distributed) -- umum dipakai di
        industri meski punya keterbatasan untuk horizon yang sangat panjang.
        """
        return daily_var * np.sqrt(horizon_days)

    @staticmethod
    def conditional_var(returns: list[float], confidence_level: float = 0.95) -> float:
        """
        Menghitung Conditional VaR / Expected Shortfall (CVaR/ES): rata-rata
        kerugian PADA SAAT kerugian melampaui VaR threshold.

        CVaR memberikan gambaran seberapa parah kerugian di ekor distribusi
        (tail risk), sesuatu yang tidak ditangkap oleh VaR biasa -- ini
        detail yang sering ditanyakan di interview quant risk management.
        """
        returns_array = np.array(returns)
        percentile = (1 - confidence_level) * 100
        var_threshold = np.percentile(returns_array, percentile)

        tail_losses = returns_array[returns_array <= var_threshold]
        if len(tail_losses) == 0:
            return abs(min(var_threshold, 0.0))

        return abs(min(np.mean(tail_losses), 0.0))
