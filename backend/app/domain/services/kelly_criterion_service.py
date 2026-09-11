"""
Domain Service: KellyCriterionService

Mengimplementasikan Kelly Criterion, formula klasik untuk menentukan
fraksi optimal modal yang harus dipertaruhkan/diinvestasikan agar
pertumbuhan modal jangka panjang (geometric growth rate) maksimal.

Referensi: Kelly (1956), "A New Interpretation of Information Rate".
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class KellyResult:
    """Hasil kalkulasi Kelly Criterion."""

    kelly_fraction: float
    half_kelly_fraction: float
    expected_growth_rate: float


class KellyCriterionService:
    """Domain service untuk kalkulasi Kelly Criterion."""

    @staticmethod
    def binary_kelly(win_probability: float, win_loss_ratio: float) -> KellyResult:
        """
        Kelly Criterion klasik untuk taruhan biner (win/lose).

        Rumus: f* = p - (1-p)/b = p - q/b
        di mana p=probabilitas menang, q=probabilitas kalah, b=rasio
        odds (berapa kali modal yang didapat per unit yang dipertaruhkan
        jika menang).

        Juga menghitung "Half Kelly" -- praktik umum di industri untuk
        mengurangi risiko drawdown ekstrem dengan hanya bertaruh setengah
        dari fraksi Kelly penuh, mengorbankan sedikit growth rate demi
        stabilitas yang jauh lebih baik.
        """
        if not 0 < win_probability < 1:
            raise ValueError("win_probability harus di antara 0 dan 1")
        if win_loss_ratio <= 0:
            raise ValueError("win_loss_ratio harus lebih besar dari nol")

        loss_probability = 1 - win_probability
        kelly_fraction = win_probability - (loss_probability / win_loss_ratio)

        # Kelly fraction negatif berarti peluang ini tidak menguntungkan
        # secara ekspektasi -- tidak boleh bertaruh sama sekali (clip ke 0).
        kelly_fraction = max(kelly_fraction, 0.0)

        expected_growth_rate = (
            win_probability * (1 + kelly_fraction * win_loss_ratio)
            + loss_probability * (1 - kelly_fraction)
        )

        return KellyResult(
            kelly_fraction=kelly_fraction,
            half_kelly_fraction=kelly_fraction / 2,
            expected_growth_rate=expected_growth_rate,
        )

    @staticmethod
    def continuous_kelly(expected_return: float, variance: float) -> KellyResult:
        """
        Kelly Criterion untuk return kontinu (relevan untuk trading/investasi
        sungguhan, bukan taruhan biner).

        Rumus: f* = mu / sigma^2

        di mana mu=expected return aset, sigma^2=variance return aset.
        Ini merepresentasikan fraksi optimal MODAL (bisa >1 jika leverage
        diizinkan) yang sebaiknya dialokasikan ke aset tersebut untuk
        memaksimalkan expected log growth rate portfolio jangka panjang.
        """
        if variance <= 0:
            raise ValueError("variance harus lebih besar dari nol")

        kelly_fraction = expected_return / variance
        kelly_fraction = max(kelly_fraction, 0.0)

        # Untuk continuous Kelly, expected growth rate didekati dengan:
        # g = r + f*(mu - r) - 0.5 * f^2 * sigma^2 (asumsikan risk-free rate r=0
        # untuk simplifikasi, karena tidak selalu tersedia sebagai parameter).
        expected_growth_rate = (
            kelly_fraction * expected_return - 0.5 * (kelly_fraction**2) * variance
        )

        return KellyResult(
            kelly_fraction=kelly_fraction,
            half_kelly_fraction=kelly_fraction / 2,
            expected_growth_rate=expected_growth_rate,
        )
