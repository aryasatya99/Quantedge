"""
Domain Service: FeatureEngineeringService

Menghasilkan fitur (features) dari data harga historis untuk dipakai
model machine learning prediksi arah harga.

PENCEGAHAN DATA LEAKAGE (sama prinsipnya dengan anti look-ahead bias
di BacktestingService/Milestone 9):
Semua fitur di baris [i] HANYA menggunakan data sampai index [i].
Target label dihitung dari shift(-1), dan baris TERAKHIR akan bernilai
NaN (karena tidak ada "besok" untuk hari terakhir) -- NaN ini SENGAJA
dipertahankan sebagai float, bukan langsung dikonversi ke int, supaya
caller wajib men-drop baris tersebut secara eksplisit sebelum training.
Mengonversi NaN langsung ke int akan diam-diam menjadikannya label palsu
(0), yang merupakan bentuk data leakage/kontaminasi label yang tersembunyi.
"""

import pandas as pd


class FeatureEngineeringService:
    """Domain service untuk menghasilkan fitur ML dari data harga historis."""

    @staticmethod
    def build_features(prices: pd.Series) -> pd.DataFrame:
        """Membangun DataFrame fitur "backward-looking" dari data harga."""
        df = pd.DataFrame({"price": prices})

        df["return_1d"] = df["price"].pct_change(1)
        df["return_5d"] = df["price"].pct_change(5)

        ma20 = df["price"].rolling(window=20).mean()
        df["price_to_ma20"] = df["price"] / ma20 - 1

        df["volatility_10d"] = df["return_1d"].rolling(window=10).std()

        delta = df["price"].diff()
        gain = delta.where(delta > 0, 0).rolling(window=14).mean()
        loss = -delta.where(delta < 0, 0).rolling(window=14).mean()
        rs = gain / loss.replace(0, 1e-10)
        df["rsi_14"] = 100 - (100 / (1 + rs))

        return df

    @staticmethod
    def build_target(prices: pd.Series) -> pd.Series:
        """
        Membangun target label sebagai FLOAT (bukan int) yang sengaja
        mempertahankan NaN di baris terakhir -- caller WAJIB men-drop
        baris dengan NaN ini sebelum training, mencegah label palsu.
        """
        next_day_return = prices.pct_change(1).shift(-1)
        is_up = next_day_return > 0
        target = is_up.astype(float)
        target[next_day_return.isna()] = float("nan")
        return target
