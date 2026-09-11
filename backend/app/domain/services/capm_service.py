"""
Domain Service: CAPMService

Mengimplementasikan Capital Asset Pricing Model (CAPM), yang menjelaskan
hubungan antara risiko sistematis (Beta) suatu aset dan expected return-nya.

Rumus utama:
    Expected Return = Rf + Beta * (Rm - Rf)

di mana:
- Rf = risk-free rate
- Rm = expected market return
- Beta = Cov(asset_returns, market_returns) / Var(market_returns)

Beta > 1 berarti aset lebih volatil dari pasar (lebih agresif),
Beta < 1 berarti lebih defensif, Beta = 1 berarti bergerak persis
seperti pasar.
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class CAPMResult:
    """Hasil kalkulasi CAPM untuk satu aset."""

    beta: float
    expected_return: float
    alpha: float


class CAPMService:
    """Domain service untuk kalkulasi Capital Asset Pricing Model."""

    @staticmethod
    def calculate_beta(asset_returns: list[float], market_returns: list[float]) -> float:
        """
        Menghitung Beta: Cov(asset, market) / Var(market).

        Beta mengukur seberapa besar aset bergerak relatif terhadap
        pergerakan pasar secara keseluruhan (risiko sistematis/tidak
        terdiversifikasi).
        """
        asset_array = np.array(asset_returns)
        market_array = np.array(market_returns)

        covariance_matrix = np.cov(asset_array, market_array, ddof=1)
        covariance = covariance_matrix[0, 1]
        market_variance = covariance_matrix[1, 1]

        return float(covariance / market_variance)

    @staticmethod
    def expected_return(beta: float, risk_free_rate: float, market_return: float) -> float:
        """Menghitung expected return aset berdasarkan rumus CAPM."""
        return risk_free_rate + beta * (market_return - risk_free_rate)

    @classmethod
    def analyze(
        cls,
        asset_returns: list[float],
        market_returns: list[float],
        risk_free_rate: float,
    ) -> CAPMResult:
        """
        Menjalankan analisis CAPM lengkap: menghitung Beta, Expected
        Return (berdasarkan CAPM), dan Alpha (selisih return aktual
        rata-rata terhadap expected return CAPM -- mengukur seberapa
        besar aset "mengalahkan" ekspektasi risiko sistematisnya).
        """
        beta = cls.calculate_beta(asset_returns, market_returns)

        actual_market_return = float(np.mean(market_returns))
        expected = cls.expected_return(beta, risk_free_rate, actual_market_return)

        actual_asset_return = float(np.mean(asset_returns))
        alpha = actual_asset_return - expected

        return CAPMResult(beta=beta, expected_return=expected, alpha=alpha)
