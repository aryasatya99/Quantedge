"""
Domain Service: MovingAverageCrossoverStrategy

Strategi klasik: beli (long) ketika moving average jangka pendek
memotong ke ATAS moving average jangka panjang (golden cross), dan
keluar posisi (flat) ketika terjadi sebaliknya (death cross).

Ini adalah salah satu strategi trend-following paling fundamental
di quant finance -- sering dipakai sebagai baseline/benchmark untuk
membandingkan strategi yang lebih kompleks.
"""

import pandas as pd

from app.domain.services.strategies.base_strategy import Strategy


class MovingAverageCrossoverStrategy(Strategy):
    """Strategi golden cross / death cross berbasis dua moving average."""

    def __init__(self, short_window: int = 20, long_window: int = 50) -> None:
        if short_window >= long_window:
            raise ValueError("short_window harus lebih kecil dari long_window")
        self._short_window = short_window
        self._long_window = long_window

    def generate_signals(self, prices: pd.Series) -> pd.Series:
        """
        Menghasilkan sinyal 1 (long) saat short MA > long MA, dan 0 (flat)
        sebaliknya. Menggunakan operasi vectorized pandas (rolling mean),
        bukan loop manual, untuk performa dan kejelasan kode.
        """
        short_ma = prices.rolling(window=self._short_window).mean()
        long_ma = prices.rolling(window=self._long_window).mean()

        signals = pd.Series(0, index=prices.index, dtype=int)
        signals[short_ma > long_ma] = 1

        return signals
