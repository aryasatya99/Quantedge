"""
Domain Service: MLModelTrainingService

Melatih & mengevaluasi model klasifikasi arah harga untuk ML Signal
Engine -- menggunakan XGBoost, KONSISTEN dengan library yang SUDAH
dipakai project ini di PricePredictionService (lihat brief task Step 5:
"Do NOT immediately add XGBoost unless the repository already uses
them" -- repository ini SUDAH memakainya).

METODOLOGI PENTING -- CHRONOLOGICAL SPLIT (bukan random split): sama
prinsipnya dengan PricePredictionService/BacktestingService. Random
split untuk data time-series akan mencemari evaluasi dengan
look-ahead bias.

Model terlatih dikembalikan sebagai objek OPAQUE (`object`) di
TrainingResult -- domain layer di atasnya (use case) TIDAK
menginterogasi internal XGBClassifier, hanya meneruskannya ke
MLModelRepository untuk disimpan.
"""

from dataclasses import dataclass

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from xgboost import XGBClassifier

from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.ml.ml_dataset_validation_service import MLDatasetValidationService
from app.domain.services.ml.signal_feature_engineering_service import (
    FEATURE_COLUMNS,
    SignalFeatureEngineeringService,
)


@dataclass(frozen=True)
class TrainingResult:
    """Hasil training & evaluasi model ML Signal Engine."""

    fitted_model: object
    feature_columns: list[str]
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    roc_auc: float | None
    baseline_accuracy: float
    train_size: int
    test_size: int
    latest_probability_up: float


@dataclass(frozen=True)
class FittedModel:
    """Model terlatih TANPA evaluasi -- dipakai walk-forward backtesting yang menge-fit
    ulang berkali-kali dan mengevaluasi hasilnya lewat out-of-sample prediction
    walk-forward itu sendiri, bukan lewat internal train/test split (lihat
    MLWalkForwardService -- di sana chronological "test set" adalah observasi masa
    depan yang BELUM ada saat fit() dipanggil, jadi split internal 80/20 di
    train_and_evaluate akan sia-sia memotong data training yang seharusnya
    dipakai penuh)."""

    fitted_model: object
    feature_columns: list[str]


class MLModelTrainingService:
    """Domain service untuk training & evaluasi model ML Signal Engine (chronological split)."""

    @staticmethod
    def _build_clean_training_dataset(prices: pd.Series, horizon: int) -> pd.DataFrame:
        """
        Membangun dataset fitur+target yang SUDAH divalidasi & dibersihkan
        (dropna dari rolling warmup & target shift) -- dipakai bersama
        oleh train_and_evaluate() dan fit(), SATU-SATUNYA tempat logic ini
        ditulis supaya walk-forward backtesting tidak menduplikasi pipeline
        pembersihan data.
        """
        MLDatasetValidationService.validate_prices(prices)

        features = SignalFeatureEngineeringService.build_features(prices)
        target = SignalFeatureEngineeringService.build_target(prices, horizon=horizon)

        dataset = features[FEATURE_COLUMNS].copy()
        dataset["target"] = target
        dataset = dataset.dropna()

        MLDatasetValidationService.validate_training_dataset(dataset, target_column="target")
        return dataset

    @staticmethod
    def fit(prices: pd.Series, horizon: int = 1) -> FittedModel:
        """
        Melatih model pada SELURUH `prices` yang diberikan (tanpa held-out
        test split internal) -- dipakai walk-forward backtesting, di mana
        evaluasi out-of-sample dilakukan di LUAR fungsi ini (lihat
        MLWalkForwardService), bukan lewat train/test split di dalam data
        training itu sendiri.
        """
        dataset = MLModelTrainingService._build_clean_training_dataset(prices, horizon)
        X = dataset[FEATURE_COLUMNS]
        y = dataset["target"].astype(int)

        model = XGBClassifier(
            n_estimators=100,
            max_depth=3,
            learning_rate=0.1,
            random_state=42,
            eval_metric="logloss",
        )
        model.fit(X, y)

        return FittedModel(fitted_model=model, feature_columns=FEATURE_COLUMNS)

    @staticmethod
    def train_and_evaluate(
        prices: pd.Series,
        test_size_ratio: float = 0.2,
        horizon: int = 1,
    ) -> TrainingResult:
        features = SignalFeatureEngineeringService.build_features(prices)
        dataset = MLModelTrainingService._build_clean_training_dataset(prices, horizon)

        X = dataset[FEATURE_COLUMNS]
        y = dataset["target"].astype(int)

        # CHRONOLOGICAL SPLIT: baris awal (paling lama) untuk training,
        # baris akhir (paling baru) untuk testing -- BUKAN random split.
        split_index = int(len(dataset) * (1 - test_size_ratio))
        X_train, X_test = X.iloc[:split_index], X.iloc[split_index:]
        y_train, y_test = y.iloc[:split_index], y.iloc[split_index:]

        if len(X_train) == 0 or len(X_test) == 0:
            raise MLDatasetValidationError(
                f"test_size_ratio={test_size_ratio} menghasilkan train/test split kosong "
                f"untuk dataset berukuran {len(dataset)} baris."
            )

        model = XGBClassifier(
            n_estimators=100,
            max_depth=3,
            learning_rate=0.1,
            random_state=42,
            eval_metric="logloss",
        )
        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)
        y_proba = model.predict_proba(X_test)[:, 1]

        accuracy = float(accuracy_score(y_test, y_pred))
        precision = float(precision_score(y_test, y_pred, zero_division=0))
        recall = float(recall_score(y_test, y_pred, zero_division=0))
        f1 = float(f1_score(y_test, y_pred, zero_division=0))

        # ROC-AUC butuh kedua kelas hadir di y_test -- jika test set
        # (setelah chronological split) hanya berisi satu kelas, metrik
        # ini tidak terdefinisi secara matematis, jadi None (BUKAN 0.0
        # atau 0.5 yang akan menyesatkan pembaca laporan).
        roc_auc = float(roc_auc_score(y_test, y_proba)) if y_test.nunique() > 1 else None

        majority_class_ratio = max(y_test.mean(), 1 - y_test.mean())
        baseline_accuracy = float(majority_class_ratio)

        # PENTING: `latest_probability_up` HARUS dihitung dari baris
        # PALING BARU di seluruh deret harga (features[FEATURE_COLUMNS],
        # SEBELUM dataset di-dropna) -- BUKAN dari X (yang sudah
        # kehilangan baris terakhir karena targetnya NaN, lihat
        # SignalFeatureEngineeringService.build_target). Memakai X akan
        # melaporkan probabilitas untuk bar SEBELUM yang terbaru, bukan
        # prediksi "hari ini" yang sesungguhnya diminta caller.
        latest_features = features[FEATURE_COLUMNS].iloc[[-1]]
        latest_probability_up = float(model.predict_proba(latest_features)[0][1])

        return TrainingResult(
            fitted_model=model,
            feature_columns=FEATURE_COLUMNS,
            accuracy=accuracy,
            precision=precision,
            recall=recall,
            f1_score=f1,
            roc_auc=roc_auc,
            baseline_accuracy=baseline_accuracy,
            train_size=len(X_train),
            test_size=len(X_test),
            latest_probability_up=latest_probability_up,
        )

    @staticmethod
    def predict_probability_up(fitted_model: object, prices: pd.Series) -> float:
        """
        Menghasilkan probabilitas "naik" untuk observasi TERBARU di
        `prices`, memakai model yang SUDAH dilatih sebelumnya (lihat
        MLModelRepository) -- TIDAK melatih ulang.
        """
        MLDatasetValidationService.validate_prices(prices)

        features = SignalFeatureEngineeringService.build_features(prices)
        latest_row = features[FEATURE_COLUMNS].iloc[[-1]]

        if latest_row.isna().any(axis=None):
            raise MLDatasetValidationError(
                "Tidak cukup observasi historis untuk menghitung fitur terbaru "
                "(rolling window SMA50/RSI14 butuh minimal 50 titik harga sebelum "
                "baris terakhir)."
            )

        return float(fitted_model.predict_proba(latest_row)[0][1])
