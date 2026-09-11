"""
Domain Service: ReturnPredictionWalkForwardValidationService

Validasi parameter konfigurasi walk-forward return-prediction SEBELUM
ReturnPredictionWalkForwardService dijalankan -- MENOLAK konfigurasi
yang tidak masuk akal secara eksplisit, TIDAK PERNAH diam-diam
"memperbaikinya", mengikuti prinsip yang sama dengan
MLWalkForwardValidationService (klasifikasi).

SENGAJA TIDAK me-reuse MLWalkForwardValidationService.validate_parameters()
langsung: fungsi itu menegakkan `min_training_observations >=
MIN_OBSERVATIONS` (120) yang alasannya SPESIFIK untuk warmup rolling-
window SMA50/RSI14 di SignalFeatureEngineeringService (feature
engineering INTERNAL milik classifier). ReturnPredictionService
TIDAK melakukan feature engineering apa pun -- fitur disuplai caller
langsung (lihat return_prediction_service.py) -- jadi batas minimum
120 itu tidak relevan/salah untuk kapabilitas ini. Ambang batas yang
benar di sini adalah MIN_OBSERVATIONS milik ReturnPredictionService
sendiri (10, lihat _validate di sana), yang menjadi dasar
min_training_observations default di modul ini.
"""

import math

from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.ml.return_prediction_service import MIN_OBSERVATIONS

VALID_WINDOW_MODES = ("rolling", "expanding")


class ReturnPredictionWalkForwardValidationService:
    """Validasi parameter ReturnPredictionWalkForwardService.run()."""

    @staticmethod
    def validate_parameters(
        prices_len: int,
        features_len: int,
        training_window: int,
        prediction_horizon: int,
        retrain_every: int,
        min_training_observations: int,
        window_mode: str,
        threshold: float,
    ) -> None:
        if prices_len == 0:
            raise MLDatasetValidationError("Dataset harga kosong -- tidak ada observasi sama sekali.")

        if features_len != prices_len:
            raise MLDatasetValidationError(
                f"features berjumlah {features_len} baris, tapi prices berjumlah {prices_len} "
                "-- keduanya harus punya jumlah observasi yang sama (satu baris fitur per titik harga)."
            )

        if window_mode not in VALID_WINDOW_MODES:
            raise MLDatasetValidationError(
                f"window_mode='{window_mode}' tidak valid -- harus salah satu dari {VALID_WINDOW_MODES}."
            )

        if training_window <= 0:
            raise MLDatasetValidationError(
                f"training_window harus > 0, didapat: {training_window}"
            )
        if prediction_horizon <= 0:
            raise MLDatasetValidationError(
                f"prediction_horizon harus > 0, didapat: {prediction_horizon}"
            )
        if retrain_every <= 0:
            raise MLDatasetValidationError(
                f"retrain_every harus > 0, didapat: {retrain_every}"
            )

        if min_training_observations < MIN_OBSERVATIONS:
            raise MLDatasetValidationError(
                f"min_training_observations ({min_training_observations}) tidak boleh kurang "
                f"dari batas minimum ReturnPredictionService ({MIN_OBSERVATIONS})."
            )
        if training_window < min_training_observations:
            raise MLDatasetValidationError(
                f"training_window ({training_window}) harus >= min_training_observations "
                f"({min_training_observations}) supaya setiap siklus retraining punya cukup "
                "observasi (setelah dikurangi prediction_horizon untuk target)."
            )
        if prices_len <= training_window:
            raise MLDatasetValidationError(
                f"Dataset harga hanya berisi {prices_len} observasi -- tidak cukup untuk "
                f"training_window={training_window} DAN menyisakan minimal satu titik "
                "out-of-sample untuk diprediksi."
            )

        available_oos_room = prices_len - training_window
        if prediction_horizon >= available_oos_room:
            raise MLDatasetValidationError(
                f"prediction_horizon ({prediction_horizon}) terlalu besar untuk data yang "
                f"tersedia -- hanya {available_oos_room} observasi out-of-sample setelah "
                f"training_window={training_window}, tidak akan pernah ada satu pun prediksi "
                "yang outcome-nya bisa dievaluasi."
            )

        if not math.isfinite(threshold):
            raise MLDatasetValidationError("threshold tidak boleh NaN/Infinity.")
