"""
Domain Service: PricePredictionService

Melatih dan mengevaluasi model XGBoost untuk memprediksi arah
pergerakan harga (naik/turun) hari berikutnya.

METODOLOGI PENTING -- CHRONOLOGICAL SPLIT (bukan random split):
Untuk data time-series, split train/test HARUS berurutan berdasarkan
waktu (misal 80% data awal untuk training, 20% data akhir untuk
testing) -- BUKAN random split seperti kasus klasifikasi biasa. Random
split akan menyebabkan model "belajar" dari data masa depan relatif
terhadap sebagian data test, mencemari validitas evaluasi.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, precision_score, recall_score
from xgboost import XGBClassifier

from app.domain.services.ml.feature_engineering_service import FeatureEngineeringService

_FEATURE_COLUMNS = ["return_1d", "return_5d", "price_to_ma20", "volatility_10d", "rsi_14"]


@dataclass(frozen=True)
class PredictionResult:
    """Hasil training dan evaluasi model prediksi harga."""

    accuracy: float
    precision: float
    recall: float
    baseline_accuracy: float
    feature_importance: dict[str, float]
    train_size: int
    test_size: int
    latest_prediction: int
    latest_prediction_probability: float


class PricePredictionService:
    """Domain service untuk training dan evaluasi model prediksi arah harga."""

    @staticmethod
    def train_and_evaluate(
        prices: pd.Series,
        test_size_ratio: float = 0.2,
    ) -> PredictionResult:
        """
        Melatih model XGBoost dengan chronological split, lalu
        mengevaluasi performanya di data test (masa depan relatif
        terhadap data training).
        """
        features = FeatureEngineeringService.build_features(prices)
        target = FeatureEngineeringService.build_target(prices)

        dataset = features[_FEATURE_COLUMNS].copy()
        dataset["target"] = target

        # Buang baris dengan NaN -- baik dari rolling window awal
        # (belum cukup data historis untuk MA20/RSI14) maupun dari
        # baris terakhir (tidak ada "besok" untuk dijadikan target).
        dataset = dataset.dropna()

        X = dataset[_FEATURE_COLUMNS]
        y = dataset["target"].astype(int)

        # CHRONOLOGICAL SPLIT: data awal untuk training, data akhir
        # (paling baru) untuk testing -- BUKAN random split.
        split_index = int(len(dataset) * (1 - test_size_ratio))
        X_train, X_test = X.iloc[:split_index], X.iloc[split_index:]
        y_train, y_test = y.iloc[:split_index], y.iloc[split_index:]

        model = XGBClassifier(
            n_estimators=100,
            max_depth=3,
            learning_rate=0.1,
            random_state=42,
            eval_metric="logloss",
        )
        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)

        accuracy = float(accuracy_score(y_test, y_pred))
        precision = float(precision_score(y_test, y_pred, zero_division=0))
        recall = float(recall_score(y_test, y_pred, zero_division=0))

        # Baseline: akurasi jika HANYA menebak kelas mayoritas -- model
        # kita HARUS mengalahkan ini untuk dianggap punya nilai prediktif
        # sama sekali (sanity check standar untuk classifier apapun).
        majority_class_ratio = max(y_test.mean(), 1 - y_test.mean())
        baseline_accuracy = float(majority_class_ratio)

        feature_importance = dict(zip(_FEATURE_COLUMNS, model.feature_importances_.tolist()))

        latest_features = X.iloc[[-1]]
        latest_pred = int(model.predict(latest_features)[0])
        latest_proba = float(model.predict_proba(latest_features)[0][1])

        return PredictionResult(
            accuracy=accuracy,
            precision=precision,
            recall=recall,
            baseline_accuracy=baseline_accuracy,
            feature_importance=feature_importance,
            train_size=len(X_train),
            test_size=len(X_test),
            latest_prediction=latest_pred,
            latest_prediction_probability=latest_proba,
        )
