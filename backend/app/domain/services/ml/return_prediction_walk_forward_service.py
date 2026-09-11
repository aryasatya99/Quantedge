"""
Domain Service: ReturnPredictionWalkForwardService

Orkestrasi walk-forward TRAINING + OUT-OF-SAMPLE PREDICTION untuk
regresi return kontinu (ReturnPredictionService/XGBRegressor) --
SAMA PERSIS metodologi anti-leakage & struktur loop yang sudah
dipakai MLWalkForwardService (klasifikasi), TIDAK diduplikasi tapi
DIPARALELKAN: MLWalkForwardService terikat erat ke tipe klasifikasi
(MLSignalType, MLSignalService.generate_signal, MLWalkForwardPrediction
dengan field predicted_signal/actual_direction) yang secara semantik
TIDAK BISA menampung prediksi return kontinu tanpa mencemari domain
model klasifikasi itu -- lihat audit di PR description. Reuse yang
SESUNGGUHNYA terjadi di titik lain: `MLWalkForwardStrategyAdapter`
(generic, hanya menerima position_series apa pun) dan
`BacktestingService.run()` (tidak diubah sama sekali) dipakai APA
ADANYA oleh use case yang memanggil service ini -- TIDAK ADA engine
backtesting/adapter kedua.

INPUT: `features` (X, disuplai caller per titik waktu, SATU baris per
titik harga) + `prices` (dipakai HANYA untuk menghitung target return
kontinu & actual_return evaluasi -- BUKAN untuk feature engineering
apa pun, lihat ReturnPredictionService).

METODOLOGI ANTI-LEAKAGE (identik prinsipnya dengan MLWalkForwardService):
Pada iterasi ke-i (index integer di deret harga):
1. Jendela training HANYA berisi features/prices[train_start:i] --
   index [i] itu sendiri dan seterusnya TIDAK PERNAH termasuk data
   training.
2. Target return untuk baris training j di dalam jendela dihitung
   dari SLICE training itu sendiri (prices_window.pct_change(horizon)
   .shift(-horizon)) -- baris-baris terakhir slice yang butuh harga
   di luar slice untuk target-nya otomatis NaN dan dibuang, PERSIS
   pola SignalFeatureEngineeringService.build_target, TIDAK PERNAH
   memakai harga masa depan di luar train_end.
3. Fitur untuk prediksi di titik [i] adalah features[i] -- baris [i]
   boleh dipakai sebagai TITIK ANCHOR fitur (caller menjamin fitur
   ini hanya berisi informasi sampai/sebelum titik waktu i, lihat
   ReturnPredictionService docstring), TIDAK PERNAH dipakai sebagai
   baris TRAINING (lihat poin 1).
4. Model hanya di-retrain setiap `retrain_every` langkah -- SAMA
   PERSIS mekanisme MLWalkForwardService.
5. `actual_return` HANYA diisi setelah prices[i+horizon] benar-benar
   tersedia di dataset -- dihitung SETELAH prediksi dihasilkan, TIDAK
   PERNAH dipakai untuk menghasilkan prediksi itu sendiri.

SINYAL -> POSISI: threshold sederhana & eksplisit (predicted_return >
threshold -> long/1, selain itu -> flat/0) -- TIDAK ADA short-selling
(BacktestingService/DynamicStrategy yang sudah ada TIDAK mendukungnya,
lihat audit; posisi tetap 0/1 seperti MLWalkForwardService).
"""

import asyncio
from dataclasses import dataclass

import pandas as pd

from app.domain.entities.return_prediction_walk_forward import (
    ReturnPredictionWalkForwardPrediction,
)
from app.domain.services.ml.return_prediction_service import ReturnPredictionService
from app.domain.services.ml.return_prediction_walk_forward_validation_service import (
    MIN_OBSERVATIONS,
    ReturnPredictionWalkForwardValidationService,
)


@dataclass(frozen=True)
class ReturnPredictionWalkForwardResult:
    """Hasil walk-forward return prediction: seluruh prediksi out-of-sample + posisi per-bar."""

    predictions: list[ReturnPredictionWalkForwardPrediction]
    position_series: pd.Series


class ReturnPredictionWalkForwardService:
    """Domain service untuk menjalankan walk-forward training + out-of-sample return prediction."""

    @staticmethod
    def _build_training_dataset(
        features_window: list[list[float]], prices_window: pd.Series, horizon: int
    ) -> tuple[list[list[float]], list[float]]:
        """
        Membangun (X, y) training dari SATU jendela -- target dihitung
        HANYA dari harga di dalam jendela itu sendiri (lihat docstring
        modul poin 2), baris yang target-nya butuh harga di luar
        jendela (NaN) dibuang dari X & y secara SEJAJAR.
        """
        target = prices_window.pct_change(horizon).shift(-horizon)
        valid_mask = target.notna().to_numpy()
        X = [row for row, valid in zip(features_window, valid_mask) if valid]
        y = [float(v) for v, valid in zip(target.to_numpy(), valid_mask) if valid]
        return X, y

    @staticmethod
    async def run(
        prices: pd.Series,
        features: list[list[float]],
        training_window: int = 252,
        prediction_horizon: int = 1,
        retrain_every: int = 20,
        min_training_observations: int | None = None,
        window_mode: str = "rolling",
        threshold: float = 0.0,
        feature_names: list[str] | None = None,
    ) -> ReturnPredictionWalkForwardResult:
        effective_min_training_observations = min_training_observations or MIN_OBSERVATIONS

        ReturnPredictionWalkForwardValidationService.validate_parameters(
            prices_len=len(prices),
            features_len=len(features),
            training_window=training_window,
            prediction_horizon=prediction_horizon,
            retrain_every=retrain_every,
            min_training_observations=effective_min_training_observations,
            window_mode=window_mode,
            threshold=threshold,
        )

        n = len(prices)
        positions = [0] * n
        predictions: list[ReturnPredictionWalkForwardPrediction] = []

        fitted = None
        train_start = 0
        train_end = 0

        for i in range(training_window, n):
            due_for_retrain = fitted is None or (i - training_window) % retrain_every == 0
            if due_for_retrain:
                train_start = 0 if window_mode == "expanding" else i - training_window
                train_end = i  # EKSKLUSIF -- prices[i]/features[i] dan seterusnya TIDAK dipakai training.
                features_window = features[train_start:train_end]
                prices_window = prices.iloc[train_start:train_end]
                X_train, y_train = ReturnPredictionWalkForwardService._build_training_dataset(
                    features_window, prices_window, prediction_horizon
                )
                # Satu-satunya operasi CPU-heavy (fit XGBoost) di dalam loop --
                # dijalankan lewat asyncio.to_thread supaya TIDAK memblokir
                # event loop FastAPI selama retraining berulang, PERSIS pola
                # MLWalkForwardService.
                fitted = await asyncio.to_thread(
                    ReturnPredictionService.fit, X_train, y_train, feature_names
                )

            predicted_return = ReturnPredictionService.predict_one(
                fitted.fitted_model, features[i]
            )
            positions[i] = 1 if predicted_return > threshold else 0

            actual_return: float | None = None
            future_index = i + prediction_horizon
            if future_index < n:
                actual_return = float(prices.iloc[future_index] / prices.iloc[i] - 1)

            predictions.append(
                ReturnPredictionWalkForwardPrediction(
                    prediction_index=i,
                    predicted_return=predicted_return,
                    actual_return=actual_return,
                    training_start_index=train_start,
                    training_end_index=train_end,
                )
            )

        position_series = pd.Series(positions, index=prices.index, dtype=int)
        return ReturnPredictionWalkForwardResult(predictions=predictions, position_series=position_series)
