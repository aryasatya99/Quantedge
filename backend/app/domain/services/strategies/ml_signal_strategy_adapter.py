"""
Domain Service: MLSignalStrategyAdapter (Strategy Adapter)

Adapter: MLSignal (hasil ML Signal Engine) -> Strategy (kontrak
abstrak yang sudah ada, lihat base_strategy.py) -- pola yang SAMA
PERSIS dengan DynamicStrategy (Strategy Builder -> Strategy). TIDAK
ADA engine backtesting baru di sini -- `generate_signals()` yang
dihasilkan diserahkan ke BacktestingService.run() yang sudah ada,
TANPA PERUBAHAN APA PUN pada engine itu.

CAKUPAN MILESTONE INI -- SINYAL STATIS, BUKAN WALK-FORWARD:
MLSignal yang diterima adalah SATU sinyal (dari satu titik prediksi,
lihat GenerateMLSignalUseCase), bukan deret sinyal per-bar. Adapter
ini menerapkan sinyal itu secara SERAGAM ke seluruh rentang harga yang
di-backtest: posisi long (1) sepanjang rentang jika signal == BUY,
flat (0) sepanjang rentang jika signal == HOLD/SELL. Ini SENGAJA
bukan simulasi "retrain & predict ulang di setiap bar historis"
(walk-forward ML backtesting) -- itu di luar cakupan milestone
pertama ini (lihat brief task Step 11: "if UI/architecture changes
would be major, keep first milestone backend-only and document the
integration point"). Hasil backtest lewat adapter ini HARUS dibaca
sebagai "seberapa baik posisi long konstan berdasarkan satu sinyal
ML saat ini", BUKAN performa strategi ML yang di-retrain terus-menerus.
"""

import pandas as pd

from app.domain.entities.ml_signal import MLSignal, MLSignalType
from app.domain.services.strategies.base_strategy import Strategy


class MLSignalStrategyAdapter(Strategy):
    """Strategy yang menerapkan satu MLSignal secara seragam ke seluruh rentang backtest."""

    def __init__(self, signal: MLSignal) -> None:
        self._signal = signal

    def generate_signals(self, prices: pd.Series) -> pd.Series:
        position = 1 if self._signal.signal == MLSignalType.BUY else 0
        return pd.Series([position] * len(prices), index=prices.index, dtype=int)
