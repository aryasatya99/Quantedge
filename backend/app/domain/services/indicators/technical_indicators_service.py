"""
Domain Service: TechnicalIndicatorsService

Kalkulasi indikator teknikal standar, dipakai bersama oleh
MovingAverageCrossoverStrategy (SMA) dan StrategyDefinition builder
(SMA/EMA/RSI). Semua fungsi murni (pure, deterministic, vectorized
pandas) -- TIDAK ada state, TIDAK ada I/O, sama seperti domain service
lain di project ini (CAPMService, MonteCarloService, dst).

HANYA SMA/EMA/RSI yang diimplementasikan. MACD dan Bollinger Bands
SENGAJA belum didukung -- lihat catatan di
app/domain/entities/strategy_definition.py (IndicatorType).
"""

import pandas as pd


class TechnicalIndicatorsService:
    """Kalkulasi indikator teknikal dari deret harga."""

    @staticmethod
    def sma(prices: pd.Series, period: int) -> pd.Series:
        """Simple Moving Average -- rata-rata bergerak sederhana."""
        return prices.rolling(window=period).mean()

    @staticmethod
    def ema(prices: pd.Series, period: int) -> pd.Series:
        """Exponential Moving Average -- rata-rata bergerak eksponensial (bobot lebih besar untuk data terbaru)."""
        return prices.ewm(span=period, adjust=False).mean()

    @staticmethod
    def rsi(prices: pd.Series, period: int) -> pd.Series:
        """
        Relative Strength Index (RSI Wilder) -- osilator momentum 0-100.
        Menggunakan Wilder's smoothing (exponential moving average dengan
        alpha = 1/period), formula standar yang sama dengan implementasi
        RSI konvensional (TA-Lib, kebanyakan platform charting).
        """
        delta = prices.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()

        relative_strength = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + relative_strength))

        # RSI = 100 saat avg_loss = 0 (harga selalu naik) -- pembagian
        # avg_gain/0 menghasilkan inf yang benar secara matematis
        # menuju RSI=100, tapi tulis eksplisit untuk kejelasan & menghindari NaN.
        rsi = rsi.where(avg_loss != 0, 100.0)
        rsi = rsi.where(~((avg_gain == 0) & (avg_loss == 0)), 50.0)

        return rsi
