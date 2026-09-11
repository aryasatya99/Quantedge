"""
Application Helper: ResolveHistoricalMlFeaturesUseCase

Logika resolusi symbol+rentang tanggal -> (features, prices) SIAP
PAKAI untuk ML regresi -- di-EKSTRAK sebagai helper KECIL yang di-reuse
oleh RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase
DAN CompareMlStrategyToBaselineFromHistoricalDataUseCase (KEDUANYA
butuh (features, prices) yang IDENTIK dari symbol+rentang tanggal yang
SAMA, lihat brief task milestone: "Kedua strategi HARUS memakai symbol/
periode/cost/slippage yang identik") -- TIDAK diduplikasi antara
keduanya, TIDAK ADA engine ML/backtesting baru di sini sama sekali.

ALUR (SAMA PERSIS PredictReturnFromHistoricalDataUseCase, Milestone 7):
1. GetHistoricalMarketDataUseCase yang SUDAH ADA (reuse penuh, infra
   yang sama dipakai CAPM/Fama-French/Backtest/Research/ML historical).
2. SignalFeatureEngineeringService.build_features yang SUDAH ADA
   (dipakai ML Signal Engine, backward-looking murni -- baris [i]
   HANYA memakai data sampai index [i], TIDAK PERNAH data masa depan).
3. BEDA dari PredictReturnFromHistoricalDataUseCase: TIDAK membangun
   target di sini sama sekali -- ReturnPredictionWalkForwardService
   yang SUDAH ADA membangun target SENDIRI per training window (lihat
   docstring service tersebut), jadi helper ini HANYA perlu
   mengembalikan `prices` mentah (bukan target yang sudah di-drop).
4. Baris warm-up rolling-window (awal, sebelum sma_50 punya cukup
   data) DIPOTONG dari `features` MAUPUN `prices` secara BERSAMAAN
   (index sejajar tetap terjaga) -- TIDAK PERNAH diisi/interpolasi.
   Ini BUKAN pemotongan tail berbasis target (walk-forward service
   menangani NaN target internal per-window sendiri) -- HANYA
   memotong periode di mana fitur benar-benar tidak bisa dihitung.
"""

from dataclasses import dataclass
from datetime import date

import pandas as pd

from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.services.ml.signal_feature_engineering_service import (
    FEATURE_COLUMNS,
    SignalFeatureEngineeringService,
)

# rolling window terpanjang yang dipakai SignalFeatureEngineeringService
# (sma_50_ratio) -- SAMA PERSIS konstanta yang dipakai
# PredictReturnFromHistoricalDataUseCase (Milestone 7).
_FEATURE_WARMUP_BARS = 50
# Minimal observasi SETELAH warm-up supaya walk-forward punya cukup
# data untuk training_window default (252) + buffer -- kalau caller
# memakai training_window lebih kecil, validasi
# ReturnPredictionWalkForwardValidationService yang SUDAH ADA tetap
# jadi otoritas akhir (helper ini hanya penjaga awal yang longgar).
_MIN_RAW_OBSERVATIONS = _FEATURE_WARMUP_BARS + 20


@dataclass(frozen=True)
class HistoricalMlFeaturesResolution:
    """
    Hasil resolusi -- `features`/`prices` None kalau resolusi gagal
    (`reason` terisi, TIDAK PERNAH kosong tanpa penjelasan).
    """

    features: list[list[float]] | None
    prices: list[float] | None
    feature_names: list[str] | None
    reason: str | None
    observations_used: int


class ResolveHistoricalMlFeaturesUseCase:
    """Helper untuk meresolusi (features, prices) siap pakai dari symbol + rentang tanggal."""

    def __init__(self, get_historical_market_data_use_case: GetHistoricalMarketDataUseCase) -> None:
        self._get_historical_market_data_use_case = get_historical_market_data_use_case

    async def execute(
        self, symbol: str, start_date: date, end_date: date
    ) -> HistoricalMlFeaturesResolution:
        try:
            historical_result = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(symbol=symbol, start_date=start_date, end_date=end_date)
            )
        except DomainError as exc:
            return HistoricalMlFeaturesResolution(
                features=None,
                prices=None,
                feature_names=None,
                reason=str(exc),
                observations_used=0,
            )

        bars = historical_result.bars
        if len(bars) < _MIN_RAW_OBSERVATIONS:
            return HistoricalMlFeaturesResolution(
                features=None,
                prices=None,
                feature_names=None,
                reason=(
                    f"Only {len(bars)} historical observation(s) available for "
                    f"{symbol} in the requested range -- at least "
                    f"{_MIN_RAW_OBSERVATIONS} are required (feature warm-up)."
                ),
                observations_used=len(bars),
            )

        prices = pd.Series([float(b.close) for b in bars])
        features_df = SignalFeatureEngineeringService.build_features(prices)[FEATURE_COLUMNS]

        # Potong warm-up (baris fitur yang masih NaN) dari FITUR MAUPUN
        # HARGA secara bersamaan -- index tetap sejajar 1:1 setelahnya,
        # TIDAK PERNAH diisi/interpolasi. Tail TIDAK dipotong di sini
        # (lihat docstring modul) -- ReturnPredictionWalkForwardService
        # menangani NaN target akhir per-window sendiri.
        first_valid_index = features_df.dropna().index.min()
        if first_valid_index is None:
            return HistoricalMlFeaturesResolution(
                features=None,
                prices=None,
                feature_names=None,
                reason=(
                    f"Unable to compute features for {symbol} -- all rows contain NaN "
                    "after warm-up."
                ),
                observations_used=len(bars),
            )

        truncated_features = features_df.loc[first_valid_index:]
        truncated_prices = prices.loc[first_valid_index:]

        return HistoricalMlFeaturesResolution(
            features=truncated_features.to_numpy().tolist(),
            prices=truncated_prices.to_numpy().tolist(),
            feature_names=FEATURE_COLUMNS,
            reason=None,
            observations_used=len(bars),
        )
