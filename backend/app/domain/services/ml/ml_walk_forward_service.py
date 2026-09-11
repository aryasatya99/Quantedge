"""
Domain Service: MLWalkForwardService

Orkestrasi walk-forward backtesting untuk ML Signal Engine -- mengukur
performa model SEIRING WAKTU tanpa look-ahead bias, dengan melatih
ulang model secara periodik HANYA memakai observasi yang secara
kronologis SUDAH terjadi, lalu memprediksi observasi berikutnya yang
BELUM diketahui model saat itu.

TIDAK ADA engine backtesting P&L baru di sini -- output-nya adalah
`position_series` yang diserahkan ke MLWalkForwardStrategyAdapter lalu
BacktestingService yang sudah ada, PERSIS pola yang sama dengan
MLSignalStrategyAdapter/DynamicStrategy.

`run()` adalah `async def` -- SATU-SATUNYA alasan adalah setiap
pemanggilan MLModelTrainingService.fit() di dalam loop (operasi
CPU-heavy) dijalankan lewat `asyncio.to_thread` supaya tidak memblokir
event loop FastAPI selama retraining berulang. Urutan/logic loop itu
sendiri (indexing, target labeling, anti-leakage) sama sekali tidak
berubah -- lihat komentar di titik pemanggilan fit().

METODOLOGI ANTI-LEAKAGE:
Pada iterasi ke-i (index integer di deret harga, BUKAN tanggal):
1. Jendela training HANYA berisi prices[train_start:i] -- index [i]
   itu sendiri dan seterusnya TIDAK PERNAH termasuk data training.
2. Target label untuk baris training dihitung ulang dari SLICE
   training itu sendiri (SignalFeatureEngineeringService.build_target
   dipanggil hanya dengan data di dalam slice) -- baris-baris terakhir
   slice yang butuh observasi di luar slice untuk label-nya otomatis
   menjadi NaN dan dibuang oleh MLModelTrainingService, BUKAN
   dipertahankan dengan label dari luar slice. Ini menjamin model TIDAK
   PERNAH "melihat" hasil masa depan lewat target.
3. Fitur untuk prediksi di titik [i] dihitung dari prices[train_start:i+1]
   -- baris [i] boleh dipakai sebagai TITIK ANCHOR fitur (SMA/RSI dsb
   sampai hari ini), tapi TIDAK PERNAH dipakai sebagai baris TRAINING
   (lihat poin 1) karena label baris [i] membutuhkan prices[i+horizon]
   yang belum diketahui.
4. Model hanya di-retrain setiap `retrain_every` langkah -- di antara
   retraining, model TERAKHIR yang sudah dilatih (hanya dari data masa
   lalu) dipakai untuk memprediksi titik-titik berikutnya secara
   berurutan (TIDAK PERNAH dilatih ulang dengan data yang baru saja
   "terlihat").
5. `actual_direction`/`correct` HANYA diisi setelah prices[i+horizon]
   benar-benar tersedia di dataset -- dihitung SETELAH prediksi
   dihasilkan, tidak pernah dipakai untuk menghasilkan prediksi itu
   sendiri.

WINDOW MODE:
- "rolling" (DEFAULT): jendela training bergeser maju dengan ukuran
  TETAP (training_window observasi paling baru sebelum titik prediksi)
  -- cocok untuk pasar yang berubah karakteristiknya seiring waktu
  (regime change), dan sesuai dengan contoh eksplisit di brief task
  ("Days 1-252 -> train, Day 253 predict; Days 2-253 -> train, Day 254
  predict").
- "expanding": jendela training mulai dari observasi PALING AWAL
  (index 0) sampai titik prediksi -- memakai SELURUH histori yang
  tersedia, cocok kalau ingin memanfaatkan semua data historis
  (trade-off: model bisa jadi lambat beradaptasi ke regime baru).
"""

import asyncio
from dataclasses import dataclass

import pandas as pd

from app.domain.entities.ml_signal import MLSignalType
from app.domain.entities.ml_walk_forward import MLWalkForwardPrediction
from app.domain.services.ml.ml_dataset_validation_service import MIN_OBSERVATIONS
from app.domain.services.ml.ml_model_training_service import MLModelTrainingService
from app.domain.services.ml.ml_signal_service import (
    DEFAULT_BUY_THRESHOLD,
    DEFAULT_SELL_THRESHOLD,
    MLSignalService,
)
from app.domain.services.ml.ml_walk_forward_validation_service import (
    MLWalkForwardValidationService,
)


@dataclass(frozen=True)
class MLWalkForwardResult:
    """Hasil walk-forward backtesting: seluruh prediksi out-of-sample + posisi per-bar."""

    predictions: list[MLWalkForwardPrediction]
    position_series: pd.Series


class MLWalkForwardService:
    """Domain service untuk menjalankan walk-forward training + out-of-sample prediction."""

    @staticmethod
    async def run(
        prices: pd.Series,
        symbol: str,
        training_window: int = 252,
        prediction_horizon: int = 1,
        retrain_every: int = 20,
        min_training_observations: int | None = None,
        window_mode: str = "rolling",
        buy_threshold: float = DEFAULT_BUY_THRESHOLD,
        sell_threshold: float = DEFAULT_SELL_THRESHOLD,
        model_name: str = "xgboost_signal_v1",
        model_version: str = "1.0",
    ) -> MLWalkForwardResult:
        effective_min_training_observations = min_training_observations or MIN_OBSERVATIONS

        MLWalkForwardValidationService.validate_parameters(
            prices_len=len(prices),
            training_window=training_window,
            prediction_horizon=prediction_horizon,
            retrain_every=retrain_every,
            min_training_observations=effective_min_training_observations,
            window_mode=window_mode,
        )

        n = len(prices)
        positions = [0] * n
        predictions: list[MLWalkForwardPrediction] = []

        fitted_model = None
        train_start = 0
        train_end = 0

        for i in range(training_window, n):
            due_for_retrain = fitted_model is None or (i - training_window) % retrain_every == 0
            if due_for_retrain:
                train_start = 0 if window_mode == "expanding" else i - training_window
                train_end = i  # EKSKLUSIF -- prices[i] dan seterusnya TIDAK dipakai training.
                training_slice = prices.iloc[train_start:train_end]
                # Satu-satunya operasi CPU-heavy (fit XGBoost) di dalam loop --
                # dijalankan lewat asyncio.to_thread supaya TIDAK memblokir
                # event loop FastAPI selama retraining berulang (lihat
                # RunMLWalkForwardBacktestUseCase). Seluruh logic loop lainnya
                # (indexing, prediction, target labeling) TETAP berjalan apa
                # adanya -- HANYA titik fit() ini yang dipindah eksekusinya,
                # urutan/boundary/anti-leakage sama sekali tidak berubah.
                fitted_model = await asyncio.to_thread(
                    MLModelTrainingService.fit, training_slice, horizon=prediction_horizon
                )

            prediction_slice = prices.iloc[train_start : i + 1]  # inklusif prices[i] sebagai anchor
            probability_up = MLModelTrainingService.predict_probability_up(
                fitted_model.fitted_model, prediction_slice
            )

            signal = MLSignalService.generate_signal(
                symbol=symbol,
                probability_up=probability_up,
                model_name=model_name,
                model_version=model_version,
                buy_threshold=buy_threshold,
                sell_threshold=sell_threshold,
            )
            positions[i] = 1 if signal.signal == MLSignalType.BUY else 0

            actual_direction: int | None = None
            correct: bool | None = None
            future_index = i + prediction_horizon
            if future_index < n:
                actual_direction = 1 if prices.iloc[future_index] > prices.iloc[i] else 0
                predicted_direction = 1 if probability_up >= 0.5 else 0
                correct = predicted_direction == actual_direction

            predictions.append(
                MLWalkForwardPrediction(
                    prediction_index=i,
                    symbol=symbol,
                    predicted_signal=signal.signal,
                    predicted_probability=probability_up,
                    actual_direction=actual_direction,
                    correct=correct,
                    model_name=model_name,
                    model_version=model_version,
                    training_start_index=train_start,
                    training_end_index=train_end,
                )
            )

        position_series = pd.Series(positions, index=prices.index, dtype=int)
        return MLWalkForwardResult(predictions=predictions, position_series=position_series)
