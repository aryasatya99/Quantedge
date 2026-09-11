"""
Domain Service: SignalFeatureEngineeringService

Menghasilkan fitur untuk ML Signal Engine (train/predict) dari deret
harga CLOSE historis. Berbeda dari FeatureEngineeringService yang
sudah ada (dipakai khusus oleh endpoint lama POST /ml/predict-direction
-- SENGAJA TIDAK disentuh untuk menjaga API contract lama), service
ini dipakai oleh Signal Engine yang baru (POST /ml/train, POST
/ml/signal) dan MEREUSE TechnicalIndicatorsService (SMA/RSI) alih-alih
menduplikasi rumus indikator yang sudah ada untuk Strategy Builder.

PENCEGAHAN DATA LEAKAGE -- prinsip yang sama dengan
FeatureEngineeringService/BacktestingService:
Setiap fitur di baris [i] HANYA memakai data sampai index [i]
(rolling/backward-looking). Target dihitung dari shift(-1) sehingga
baris TERAKHIR selalu NaN (tidak ada "besok") -- caller WAJIB
men-drop baris NaN itu secara eksplisit sebelum training, tidak
pernah didiamkan menjadi label palsu.

Tidak ada fitur volume/ATR di sini -- infrastruktur historical market
data saat ini (lihat UnavailableHistoricalMarketDataProvider) belum
punya vendor riil terpasang, dan endpoint ini menerima deret harga
CLOSE saja (bukan OHLCV lengkap), jadi menambahkan fitur volume/ATR
berarti mengarang data yang tidak pernah benar-benar tersedia.
"""

import numpy as np
import pandas as pd

from app.domain.services.indicators.technical_indicators_service import (
    TechnicalIndicatorsService,
)

FEATURE_COLUMNS = [
    "return_1d",
    "log_return_1d",
    "momentum_5d",
    "momentum_10d",
    "sma_10_ratio",
    "sma_20_ratio",
    "sma_50_ratio",
    "volatility_10d",
    "rsi_14",
]


class SignalFeatureEngineeringService:
    """Domain service untuk menghasilkan fitur & target ML Signal Engine dari deret harga close."""

    @staticmethod
    def build_features(prices: pd.Series) -> pd.DataFrame:
        """Membangun DataFrame fitur backward-looking dari deret harga close."""
        df = pd.DataFrame({"price": prices})

        df["return_1d"] = df["price"].pct_change(1)
        df["log_return_1d"] = np.log(df["price"] / df["price"].shift(1))

        df["momentum_5d"] = df["price"].pct_change(5)
        df["momentum_10d"] = df["price"].pct_change(10)

        sma_10 = TechnicalIndicatorsService.sma(df["price"], 10)
        sma_20 = TechnicalIndicatorsService.sma(df["price"], 20)
        sma_50 = TechnicalIndicatorsService.sma(df["price"], 50)
        df["sma_10_ratio"] = df["price"] / sma_10 - 1
        df["sma_20_ratio"] = df["price"] / sma_20 - 1
        df["sma_50_ratio"] = df["price"] / sma_50 - 1

        df["volatility_10d"] = df["return_1d"].rolling(window=10).std()

        df["rsi_14"] = TechnicalIndicatorsService.rsi(df["price"], 14)

        return df

    @staticmethod
    def build_target(prices: pd.Series, horizon: int = 1) -> pd.Series:
        """
        Target biner: 1 jika harga `horizon` bar ke depan LEBIH TINGGI
        dari harga sekarang, else 0. Baris tanpa "masa depan" yang
        cukup (horizon terakhir) bernilai NaN sebagai float -- caller
        WAJIB men-drop baris ini sebelum training (lihat
        MLDatasetValidationService).
        """
        future_return = prices.pct_change(horizon).shift(-horizon)
        is_up = future_return > 0
        target = is_up.astype(float)
        target[future_return.isna()] = float("nan")
        return target
