"""
Domain Service: MLDatasetValidationService

Validasi dataset ML Signal Engine SEBELUM feature engineering/training
-- MENOLAK data yang mencurigakan secara eksplisit (raise
MLDatasetValidationError), TIDAK PERNAH diam-diam "memperbaiki" nilai
yang salah, mengikuti prinsip yang sama dengan
HistoricalPriceValidationService (lihat brief task Step 8).
"""

import math

import pandas as pd

from app.domain.exceptions.domain_exceptions import MLDatasetValidationError

# Observasi minimum supaya SMA50 + RSI14 (indikator dengan window
# terpanjang di SignalFeatureEngineeringService) sempat berhenti NaN
# DAN masih menyisakan cukup baris untuk chronological train/test split
# yang bermakna -- angka ini BUKAN sembarang, lihat
# test_ml_dataset_validation_service.py untuk kasus batas persisnya.
MIN_OBSERVATIONS = 120


class MLDatasetValidationService:
    """Validasi deret harga close & target ML sebelum dipakai untuk training/prediksi."""

    @staticmethod
    def validate_prices(prices: pd.Series) -> None:
        """Memvalidasi deret harga close mentah sebelum feature engineering."""
        if len(prices) == 0:
            raise MLDatasetValidationError("Dataset harga kosong -- tidak ada observasi sama sekali.")

        if len(prices) < MIN_OBSERVATIONS:
            raise MLDatasetValidationError(
                f"Dataset harga hanya berisi {len(prices)} observasi -- minimal "
                f"{MIN_OBSERVATIONS} dibutuhkan supaya SMA50/RSI14 punya cukup data "
                "warmup dan masih menyisakan observasi untuk chronological split."
            )

        for value in prices:
            if value is None or (isinstance(value, float) and math.isnan(value)):
                raise MLDatasetValidationError("Dataset harga mengandung nilai NaN.")
            if isinstance(value, float) and math.isinf(value):
                raise MLDatasetValidationError("Dataset harga mengandung nilai Infinity.")
            if value <= 0:
                raise MLDatasetValidationError(
                    f"Dataset harga mengandung nilai <= 0 (nilai: {value}) -- harga harus positif."
                )

        if prices.nunique() <= 1:
            raise MLDatasetValidationError(
                "Deret harga konstan (semua nilai sama) -- target arah harga tidak "
                "akan punya variansi sama sekali, model tidak bisa belajar apa pun."
            )

    @staticmethod
    def validate_training_dataset(features_with_target: pd.DataFrame, target_column: str) -> None:
        """
        Memvalidasi dataset SETELAH feature engineering + drop NaN
        (rolling warmup & target shift) -- memastikan masih ada cukup
        observasi untuk chronological split dan target masih punya
        variansi (bukan konstan semua 0 atau semua 1 setelah warmup
        dibuang).
        """
        if len(features_with_target) < 30:
            raise MLDatasetValidationError(
                f"Hanya {len(features_with_target)} observasi valid tersisa setelah "
                "rolling-window warmup & target shift dibuang -- minimal 30 dibutuhkan "
                "untuk chronological train/test split yang bermakna."
            )

        target = features_with_target[target_column]
        if target.nunique() <= 1:
            raise MLDatasetValidationError(
                "Target setelah pembersihan hanya punya satu kelas (semua UP atau "
                "semua DOWN) -- model klasifikasi tidak bisa dilatih dari data seperti ini."
            )

        feature_columns = [c for c in features_with_target.columns if c != target_column]
        if features_with_target[feature_columns].isna().any().any():
            raise MLDatasetValidationError(
                "Dataset fitur masih mengandung NaN setelah pembersihan -- kemungkinan "
                "bug di feature engineering, TIDAK diperbaiki diam-diam."
            )
        if not features_with_target[feature_columns].apply(lambda col: col.abs().lt(float("inf"))).all().all():
            raise MLDatasetValidationError("Dataset fitur mengandung nilai Infinity setelah pembersihan.")
