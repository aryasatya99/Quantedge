"""
Domain Service: MLWalkForwardValidationService

Validasi parameter konfigurasi walk-forward backtesting SEBELUM
MLWalkForwardService dijalankan -- MENOLAK konfigurasi yang tidak
masuk akal secara eksplisit, TIDAK PERNAH diam-diam "memperbaikinya"
(mis. mengecilkan training_window supaya "muat"), mengikuti prinsip
yang sama dengan MLDatasetValidationService.
"""

from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.ml.ml_dataset_validation_service import MIN_OBSERVATIONS

VALID_WINDOW_MODES = ("rolling", "expanding")


class MLWalkForwardValidationService:
    """Validasi parameter MLWalkForwardService.run()."""

    @staticmethod
    def validate_parameters(
        prices_len: int,
        training_window: int,
        prediction_horizon: int,
        retrain_every: int,
        min_training_observations: int,
        window_mode: str,
    ) -> None:
        if prices_len == 0:
            raise MLDatasetValidationError("Dataset harga kosong -- tidak ada observasi sama sekali.")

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
                f"min_training_observations ({min_training_observations}) tidak boleh "
                f"kurang dari batas minimum global MLDatasetValidationService "
                f"({MIN_OBSERVATIONS}) -- SMA50/RSI14 butuh warmup itu."
            )
        if training_window < min_training_observations:
            raise MLDatasetValidationError(
                f"training_window ({training_window}) harus >= min_training_observations "
                f"({min_training_observations}) supaya setiap siklus retraining punya "
                "cukup observasi."
            )

        if prices_len <= training_window:
            raise MLDatasetValidationError(
                f"Dataset harga hanya berisi {prices_len} observasi -- tidak cukup untuk "
                f"training_window={training_window} DAN menyisakan minimal satu titik "
                "out-of-sample untuk diprediksi."
            )

        # Butuh MINIMAL satu prediksi yang outcome-nya bisa dievaluasi
        # (bukan cuma dihasilkan) -- kalau prediction_horizon terlalu
        # besar relatif terhadap sisa observasi setelah training_window,
        # SETIAP prediksi walk-forward akan actual_direction=None
        # selamanya, membuat seluruh evaluasi tidak berguna.
        available_oos_room = prices_len - training_window
        if prediction_horizon >= available_oos_room:
            raise MLDatasetValidationError(
                f"prediction_horizon ({prediction_horizon}) terlalu besar untuk data yang "
                f"tersedia -- hanya {available_oos_room} observasi out-of-sample setelah "
                f"training_window={training_window}, tidak akan pernah ada satu pun "
                "prediksi yang outcome-nya bisa dievaluasi."
            )
