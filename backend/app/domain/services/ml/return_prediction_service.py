"""
Domain Service: ReturnPredictionService

Melatih model regresi ML (XGBRegressor) untuk memprediksi NILAI return
kontinu (BUKAN arah naik/turun -- lihat PricePredictionService/
MLModelTrainingService untuk klasifikasi arah harga, yang TIDAK
diduplikasi/digantikan di sini, kapabilitas yang berbeda).

XGBoost (XGBRegressor) dipilih KONSISTEN dengan library yang SUDAH
dipakai project ini untuk seluruh model ML lain (PricePredictionService,
MLModelTrainingService memakai XGBClassifier) -- TIDAK ADA library
regresi kedua yang diperkenalkan.

MILESTONE 13: RandomForestRegressor ditambahkan sebagai `model_type`
KEDUA (scikit-learn, SUDAH ADA sebagai dependency project -- TIDAK ADA
library baru) -- satu-satunya model tambahan, dipilih karena keluarga
algoritma yang genuinely berbeda (bagging vs boosting XGBoost),
sehingga model comparison antar-algoritma (lihat
CompareReturnPredictionModelsUseCase) bermakna secara statistik, bukan
sekadar menambah model demi kuantitas. Hyperparameter tuning opsional
(`tune_hyperparameters=True`) memakai TimeSeriesSplit + manual grid
search (lihat _tune_hyperparameters untuk alasan TIDAK memakai
sklearn.GridSearchCV) -- TIDAK PERNAH random K-fold, dan HANYA
menyentuh porsi training dari chronological split, tidak pernah test
set.

INPUT: features (X) & target returns (y) disediakan LANGSUNG oleh
caller (raw-array, SAMA PERSIS pola FactorRegressionService/
PortfolioMathService) -- TIDAK ADA feature engineering baru di sini.
FeatureEngineeringService/SignalFeatureEngineeringService yang sudah
ada membangun TARGET KLASIFIKASI (naik/turun biner), bukan target
return kontinu, jadi tidak bisa di-reuse langsung untuk kapabilitas
ini tanpa mengubah semantiknya -- caller (mis. yang sudah menghitung
lagged return/volatility/momentum sendiri) bertanggung jawab penuh
atas fitur & target yang disuplai, TIDAK ADA data yang dikarang di sini.

METODOLOGI -- CHRONOLOGICAL SPLIT (bukan random split): SAMA PERSIS
prinsip yang sudah dipakai PricePredictionService/MLModelTrainingService/
BacktestingService. Observasi awal (kronologis) dipakai training,
observasi akhir (paling baru) dipakai test/evaluasi out-of-sample --
TIDAK PERNAH random shuffle, yang akan mencemari evaluasi dengan
look-ahead bias (model "belajar" dari observasi yang secara temporal
terjadi SETELAH titik yang sedang dievaluasi).
"""

import itertools
from dataclasses import dataclass
from math import isfinite, sqrt

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import TimeSeriesSplit
from xgboost import XGBRegressor

from app.domain.exceptions.domain_exceptions import MLDatasetValidationError

MIN_OBSERVATIONS = 10
# R^2 secara matematis TIDAK terdefinisi untuk <2 observasi test
# (sklearn.metrics.r2_score diam-diam mengembalikan NaN + warning
# untuk n=1 -- lihat test_test_size_ratio_producing_single_test_row_rejected).
# TIDAK PERNAH membiarkan NaN itu bocor ke caller, ditolak eksplisit.
_MIN_TEST_OBSERVATIONS = 2

# Model kedua (RandomForestRegressor) ditambahkan Milestone 13 SATU-
# SATUNYA algoritma baru -- keluarga model yang genuinely berbeda dari
# XGBoost (bagging vs boosting) sehingga model comparison (M13)
# bermakna, bukan sekadar menambah model demi kuantitas. Kedua model
# TETAP scikit-learn-compatible (fit/predict/feature_importances_),
# TIDAK ADA library baru diperkenalkan (xgboost & scikit-learn keduanya
# SUDAH ADA sebagai dependency project).
_SUPPORTED_MODEL_TYPES = ("xgboost", "random_forest")

# Grid kecil, disengaja TIDAK exhaustive -- hyperparameter optimization
# di sini murni mendemonstrasikan tuning yang TIME-SERIES-SAFE (lihat
# _tune_hyperparameters: TimeSeriesSplit, BUKAN random K-fold), bukan
# pencarian grid besar yang mahal secara komputasi untuk endpoint HTTP
# yang harus merespons dalam waktu wajar.
_HYPERPARAMETER_GRIDS: dict[str, dict[str, list]] = {
    "xgboost": {
        "n_estimators": [50, 100],
        "max_depth": [2, 3, 4],
        "learning_rate": [0.05, 0.1],
    },
    "random_forest": {
        "n_estimators": [50, 100],
        "max_depth": [3, 5, None],
    },
}
# TimeSeriesSplit(n_splits=k) butuh minimal k+1 observasi training --
# tuning ditolak eksplisit (bukan diam-diam mengurangi n_splits ke titik
# yang tidak bermakna) kalau training window lebih kecil dari ini.
_MIN_TUNING_TRAIN_OBSERVATIONS = 4


@dataclass(frozen=True)
class FittedRegressor:
    """
    Model regresi terlatih TANPA evaluasi -- dipakai walk-forward
    (lihat ReturnPredictionWalkForwardService) yang menge-fit ulang
    berkali-kali dan mengevaluasi hasilnya lewat prediksi walk-forward
    out-of-sample itu sendiri, BUKAN lewat train/test split internal
    (persis pola FittedModel di MLModelTrainingService untuk
    klasifikasi).
    """

    fitted_model: object
    feature_names: list[str] | None


@dataclass(frozen=True)
class ReturnPredictionResult:
    """
    Hasil training & evaluasi out-of-sample model regresi return.

    - predictions/actual_returns: HANYA untuk observasi TEST (out-of-
      sample) -- prediksi terhadap data training TIDAK dikembalikan
      (tidak relevan untuk evaluasi generalisasi model).
    - r_squared: 1 - SS_res/SS_tot pada test set -- 1.0 kalau prediksi
      sempurna, 0.0 kalau target test konstan & prediksi juga menebak
      nilai itu persis (konvensi sklearn.metrics.r2_score, BUKAN NaN).
    """

    predictions: list[float]
    actual_returns: list[float]
    mse: float
    rmse: float
    mae: float
    r_squared: float
    train_size: int
    test_size: int
    feature_names: list[str] | None
    model_type: str = "xgboost"
    # None untuk model yang tidak mengekspos feature_importances_ native
    # (tidak ada di sini saat ini -- xgboost & random_forest KEDUANYA
    # mengekspos ini -- field tetap Optional untuk model masa depan yang
    # mungkin tidak, mis. model linear).
    feature_importance: dict[str, float] | None = None
    # None kalau tune_hyperparameters=False (hyperparameter default
    # dipakai apa adanya, tidak ada pencarian).
    best_hyperparameters: dict[str, object] | None = None


class ReturnPredictionService:
    """Domain service untuk training & evaluasi model regresi return (chronological split)."""

    @staticmethod
    def _validate_dimensions(
        features: list[list[float]],
        target_returns: list[float],
        feature_names: list[str] | None,
    ) -> None:
        """
        Validasi bentuk/finite-ness dasar -- di-reuse OLEH `_validate`
        (train_and_predict, PLUS MIN_OBSERVATIONS/ratio-specific check
        di bawah) DAN `fit` (walk-forward, jendela training-nya sendiri
        sudah divalidasi terpisah di ReturnPredictionWalkForwardService,
        jadi TIDAK butuh MIN_OBSERVATIONS=10 yang sama).
        """
        if not features or not target_returns:
            raise MLDatasetValidationError(
                "features dan target_returns tidak boleh kosong."
            )

        if len(features) != len(target_returns):
            raise MLDatasetValidationError(
                f"features berjumlah {len(features)} baris, tapi target_returns berjumlah "
                f"{len(target_returns)} -- keduanya harus punya jumlah observasi yang sama."
            )

        row_length = len(features[0])
        if row_length == 0:
            raise MLDatasetValidationError("Setiap baris features butuh minimal 1 kolom (fitur).")
        if any(len(row) != row_length for row in features):
            raise MLDatasetValidationError(
                "Setiap baris features harus memiliki jumlah kolom (fitur) yang sama."
            )

        if feature_names is not None and len(feature_names) != row_length:
            raise MLDatasetValidationError(
                f"feature_names berjumlah {len(feature_names)}, tapi features punya "
                f"{row_length} kolom -- keduanya harus sama."
            )

        for row in features:
            for value in row:
                if not isfinite(value):
                    raise MLDatasetValidationError(
                        "features tidak boleh mengandung NaN/Infinity."
                    )
        for value in target_returns:
            if not isfinite(value):
                raise MLDatasetValidationError(
                    "target_returns tidak boleh mengandung NaN/Infinity."
                )

    @staticmethod
    def _validate(
        features: list[list[float]],
        target_returns: list[float],
        feature_names: list[str] | None,
    ) -> None:
        ReturnPredictionService._validate_dimensions(features, target_returns, feature_names)

        if len(features) < MIN_OBSERVATIONS:
            raise MLDatasetValidationError(
                f"Minimal {MIN_OBSERVATIONS} observasi dibutuhkan -- hanya {len(features)} "
                "yang diberikan."
            )

    @staticmethod
    def fit(
        features: list[list[float]],
        target_returns: list[float],
        feature_names: list[str] | None = None,
    ) -> FittedRegressor:
        """
        Melatih XGBRegressor pada SELURUH `features`/`target_returns`
        yang diberikan (TANPA held-out test split internal) -- dipakai
        ReturnPredictionWalkForwardService, di mana evaluasi out-of-
        sample dilakukan DI LUAR fungsi ini (jendela training walk-
        forward SUDAH dipotong secara kronologis oleh caller).
        """
        ReturnPredictionService._validate_dimensions(features, target_returns, feature_names)

        model = XGBRegressor(
            n_estimators=100,
            max_depth=3,
            learning_rate=0.1,
            random_state=42,
        )
        model.fit(np.array(features, dtype=float), np.array(target_returns, dtype=float))

        return FittedRegressor(fitted_model=model, feature_names=feature_names)

    @staticmethod
    def predict_one(fitted_model: object, feature_row: list[float]) -> float:
        """Memprediksi SATU nilai return kontinu untuk satu baris fitur, memakai model yang SUDAH dilatih."""
        return float(fitted_model.predict(np.array([feature_row], dtype=float))[0])

    @staticmethod
    def _build_default_model(model_type: str):
        if model_type == "xgboost":
            return XGBRegressor(n_estimators=100, max_depth=3, learning_rate=0.1, random_state=42)
        if model_type == "random_forest":
            return RandomForestRegressor(n_estimators=100, max_depth=5, random_state=42)
        raise MLDatasetValidationError(
            f"model_type={model_type!r} tidak dikenal -- didukung: {_SUPPORTED_MODEL_TYPES}."
        )

    @staticmethod
    def _build_candidate_model(model_type: str, params: dict[str, object]):
        if model_type == "xgboost":
            return XGBRegressor(random_state=42, **params)
        return RandomForestRegressor(random_state=42, **params)

    @staticmethod
    def _tune_hyperparameters(
        model_type: str, X_train: np.ndarray, y_train: np.ndarray
    ) -> tuple[object, dict[str, object]]:
        """
        Hyperparameter search TIME-SERIES-SAFE: TimeSeriesSplit (BUKAN
        random K-fold) supaya setiap fold validasi internal tetap
        kronologis SETELAH fold training-nya -- tuning hanya menyentuh
        X_train/y_train (porsi training dari chronological split
        train_and_predict), test set akhir TETAP tidak tersentuh sampai
        evaluasi akhir.

        Grid loop DIIMPLEMENTASI MANUAL (bukan sklearn.GridSearchCV) --
        GridSearchCV memanggil sklearn.base.is_classifier() yang
        mengakses `__sklearn_tags__`, method yang TIDAK diimplementasi
        XGBRegressor pada kombinasi versi xgboost==2.1.3/scikit-learn==
        1.6.0 yang terpasang di environment ini (AttributeError:
        'super' object has no attribute '__sklearn_tags__' --
        inkompatibilitas dependency terverifikasi, BUKAN bug kode ini).
        TimeSeriesSplit dipakai APA ADANYA untuk fold boundary (satu-
        satunya bagian scikit-learn yang dipakai di sini), grid
        di-iterasi manual lewat itertools.product supaya kedua
        model_type (xgboost & random_forest) memakai jalur tuning yang
        IDENTIK tanpa bergantung pada API scikit-learn yang rusak untuk
        XGBRegressor.
        """
        if len(X_train) < _MIN_TUNING_TRAIN_OBSERVATIONS:
            raise MLDatasetValidationError(
                f"tune_hyperparameters=True butuh minimal {_MIN_TUNING_TRAIN_OBSERVATIONS} "
                f"observasi training untuk TimeSeriesSplit -- hanya {len(X_train)} tersedia."
            )

        n_splits = min(3, len(X_train) - 1)
        grid = _HYPERPARAMETER_GRIDS[model_type]
        param_names = list(grid.keys())
        best_params: dict[str, object] | None = None
        best_score = float("inf")

        for combination in itertools.product(*grid.values()):
            params = dict(zip(param_names, combination))
            fold_scores = []
            for train_idx, val_idx in TimeSeriesSplit(n_splits=n_splits).split(X_train):
                candidate = ReturnPredictionService._build_candidate_model(model_type, params)
                candidate.fit(X_train[train_idx], y_train[train_idx])
                fold_predictions = candidate.predict(X_train[val_idx])
                fold_scores.append(mean_squared_error(y_train[val_idx], fold_predictions))
            mean_score = float(np.mean(fold_scores))
            if mean_score < best_score:
                best_score = mean_score
                best_params = params

        best_model = ReturnPredictionService._build_candidate_model(model_type, best_params)
        best_model.fit(X_train, y_train)
        return best_model, best_params

    @staticmethod
    def _extract_feature_importance(
        model: object, feature_names: list[str] | None, num_features: int
    ) -> dict[str, float] | None:
        importances = getattr(model, "feature_importances_", None)
        if importances is None:
            return None
        names = feature_names if feature_names is not None else [f"feature_{i}" for i in range(num_features)]
        return {name: float(value) for name, value in zip(names, importances)}

    @staticmethod
    def train_and_predict(
        features: list[list[float]],
        target_returns: list[float],
        test_size_ratio: float = 0.2,
        feature_names: list[str] | None = None,
        model_type: str = "xgboost",
        tune_hyperparameters: bool = False,
    ) -> ReturnPredictionResult:
        """
        Melatih model regresi dengan chronological split (baris awal =
        training, baris akhir = test/out-of-sample), lalu mengevaluasi
        prediksi PADA TEST SET SAJA -- model tidak pernah "melihat"
        observasi test selama fit() ATAU selama hyperparameter tuning
        (lihat _tune_hyperparameters).
        """
        ReturnPredictionService._validate(features, target_returns, feature_names)
        if model_type not in _SUPPORTED_MODEL_TYPES:
            raise MLDatasetValidationError(
                f"model_type={model_type!r} tidak dikenal -- didukung: {_SUPPORTED_MODEL_TYPES}."
            )

        X = np.array(features, dtype=float)
        y = np.array(target_returns, dtype=float)
        n = len(y)

        split_index = int(n * (1 - test_size_ratio))
        X_train, X_test = X[:split_index], X[split_index:]
        y_train, y_test = y[:split_index], y[split_index:]

        if len(X_train) == 0 or len(X_test) == 0:
            raise MLDatasetValidationError(
                f"test_size_ratio={test_size_ratio} menghasilkan train/test split kosong "
                f"untuk dataset berukuran {n} baris."
            )
        if len(X_test) < _MIN_TEST_OBSERVATIONS:
            raise MLDatasetValidationError(
                f"test_size_ratio={test_size_ratio} menghasilkan hanya {len(X_test)} observasi "
                f"test untuk dataset berukuran {n} baris -- minimal {_MIN_TEST_OBSERVATIONS} "
                "dibutuhkan supaya R² terdefinisi secara matematis."
            )

        best_hyperparameters: dict[str, object] | None = None
        if tune_hyperparameters:
            model, best_hyperparameters = ReturnPredictionService._tune_hyperparameters(
                model_type, X_train, y_train
            )
        else:
            model = ReturnPredictionService._build_default_model(model_type)
            model.fit(X_train, y_train)

        y_pred = model.predict(X_test)

        mse = float(mean_squared_error(y_test, y_pred))
        rmse = sqrt(mse)
        mae = float(mean_absolute_error(y_test, y_pred))
        r_squared = float(r2_score(y_test, y_pred))
        feature_importance = ReturnPredictionService._extract_feature_importance(
            model, feature_names, X.shape[1]
        )

        return ReturnPredictionResult(
            predictions=[float(v) for v in y_pred],
            actual_returns=[float(v) for v in y_test],
            mse=mse,
            rmse=rmse,
            mae=mae,
            r_squared=r_squared,
            train_size=len(X_train),
            test_size=len(X_test),
            feature_names=feature_names,
            model_type=model_type,
            feature_importance=feature_importance,
            best_hyperparameters=best_hyperparameters,
        )
