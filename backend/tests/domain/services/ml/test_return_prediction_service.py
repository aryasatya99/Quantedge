"""
Unit Tests: ReturnPredictionService

Regression-based return prediction (XGBRegressor) -- TERPISAH dari
PricePredictionService/MLModelTrainingService (klasifikasi arah
naik/turun, tidak diduplikasi/diubah di sini). features/target_returns
disediakan LANGSUNG di setiap test (raw-array, TIDAK ADA feature
engineering di dalam service).
"""

import numpy as np
import pytest

from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.ml.return_prediction_service import (
    FittedRegressor,
    ReturnPredictionService,
)


def _synthetic_dataset(seed: int, n: int = 30, num_features: int = 2):
    rng = np.random.default_rng(seed)
    X = rng.normal(0, 1, (n, num_features))
    y = 0.001 + 0.5 * X[:, 0] - 0.3 * X[:, 1] + rng.normal(0, 0.0005, n)
    return X.tolist(), y.tolist()


class TestTrainAndPredictSuccess:
    def test_prediction_length_matches_test_size(self):
        features, targets = _synthetic_dataset(seed=1)

        result = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2
        )

        expected_test_size = len(targets) - int(len(targets) * 0.8)
        assert len(result.predictions) == expected_test_size
        assert len(result.actual_returns) == expected_test_size
        assert result.test_size == expected_test_size
        assert result.train_size == len(targets) - expected_test_size

    def test_metrics_are_hand_calculable_from_predictions_and_actuals(self):
        features, targets = _synthetic_dataset(seed=2)

        result = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.3
        )

        predictions = np.array(result.predictions)
        actuals = np.array(result.actual_returns)
        expected_mse = float(np.mean((actuals - predictions) ** 2))
        expected_mae = float(np.mean(np.abs(actuals - predictions)))
        ss_res = np.sum((actuals - predictions) ** 2)
        ss_tot = np.sum((actuals - np.mean(actuals)) ** 2)
        expected_r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 1.0

        assert result.mse == pytest.approx(expected_mse)
        assert result.rmse == pytest.approx(np.sqrt(expected_mse))
        assert result.mae == pytest.approx(expected_mae)
        assert result.r_squared == pytest.approx(expected_r2)

    def test_deterministic_across_repeated_calls(self):
        features, targets = _synthetic_dataset(seed=3)

        result_a = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2
        )
        result_b = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2
        )

        assert result_a.predictions == result_b.predictions
        assert result_a.mse == result_b.mse

    def test_feature_names_passed_through(self):
        features, targets = _synthetic_dataset(seed=4)

        result = ReturnPredictionService.train_and_predict(
            features=features,
            target_returns=targets,
            test_size_ratio=0.2,
            feature_names=["momentum", "volatility"],
        )

        assert result.feature_names == ["momentum", "volatility"]

    def test_feature_names_none_when_not_supplied(self):
        features, targets = _synthetic_dataset(seed=5)

        result = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2
        )

        assert result.feature_names is None


class TestChronologicalSplitPreventsLeakage:
    def test_train_observations_precede_test_observations(self):
        """
        Explicit proof of the temporal split: the first N rows (by
        construction, index order = chronological order) must be the
        ones used for training, and the LAST rows must be the ones
        used for test/evaluation -- never randomly shuffled.
        """
        n = 20
        # distinctly identifiable target values by position, so we can
        # verify EXACTLY which rows ended up in the test set.
        features = [[float(i), float(i) * 0.5] for i in range(n)]
        targets = [float(i) * 0.01 for i in range(n)]

        result = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2
        )

        # test_size_ratio=0.2 on n=20 -> split_index=16, test = rows 16..19
        # (the chronologically LATEST observations).
        expected_actuals = targets[16:]
        assert result.actual_returns == pytest.approx(expected_actuals)

    def test_reordering_rows_changes_the_result(self):
        """Sanity check that the split is genuinely positional (chronological),
        not e.g. accidentally sorted by value -- shuffling row order must
        change which observations land in train vs test."""
        features, targets = _synthetic_dataset(seed=9, n=20)

        original_result = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2
        )

        reversed_features = list(reversed(features))
        reversed_targets = list(reversed(targets))
        reversed_result = ReturnPredictionService.train_and_predict(
            features=reversed_features, target_returns=reversed_targets, test_size_ratio=0.2
        )

        assert original_result.actual_returns != reversed_result.actual_returns


class TestConstantTarget:
    def test_constant_target_returns_clean_r_squared_not_nan(self):
        features = [[float(i)] for i in range(15)]
        targets = [0.01] * 15

        result = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2
        )

        assert not np.isnan(result.r_squared)


class TestValidation:
    def test_empty_features_rejected(self):
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=[], target_returns=[], test_size_ratio=0.2
            )

    def test_mismatched_lengths_rejected(self):
        features, targets = _synthetic_dataset(seed=6)
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=features, target_returns=targets[:-1], test_size_ratio=0.2
            )

    def test_insufficient_observations_rejected(self):
        features, targets = _synthetic_dataset(seed=7, n=5)
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=features, target_returns=targets, test_size_ratio=0.2
            )

    def test_zero_column_feature_rows_rejected(self):
        features = [[] for _ in range(12)]
        targets = [0.01] * 12
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=features, target_returns=targets, test_size_ratio=0.2
            )

    def test_ragged_feature_rows_rejected(self):
        features = [[0.1, 0.2], [0.1], [0.3, 0.4]] + [[0.1, 0.2]] * 10
        targets = [0.01] * 13
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=features, target_returns=targets, test_size_ratio=0.2
            )

    def test_nan_in_features_rejected(self):
        features, targets = _synthetic_dataset(seed=8)
        features[0][0] = float("nan")
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=features, target_returns=targets, test_size_ratio=0.2
            )

    def test_infinity_in_target_rejected(self):
        features, targets = _synthetic_dataset(seed=10)
        targets[0] = float("inf")
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=features, target_returns=targets, test_size_ratio=0.2
            )

    def test_feature_names_length_mismatch_rejected(self):
        features, targets = _synthetic_dataset(seed=11)
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=features,
                target_returns=targets,
                test_size_ratio=0.2,
                feature_names=["only_one_name"],
            )

    def test_test_size_ratio_producing_empty_split_rejected(self):
        """Domain-level guard, independent of the schema-level gt=0 constraint."""
        features, targets = _synthetic_dataset(seed=12, n=10)
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=features, target_returns=targets, test_size_ratio=0.0
            )

    def test_test_size_ratio_producing_single_test_row_rejected(self):
        """R^2 is mathematically undefined for a 1-row test set (sklearn
        silently returns NaN) -- must be rejected explicitly, not leaked."""
        features, targets = _synthetic_dataset(seed=13, n=10)
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=features, target_returns=targets, test_size_ratio=0.1
            )


class TestFeatureImportance:
    def test_xgboost_exposes_feature_importance_keyed_by_feature_names(self):
        features, targets = _synthetic_dataset(seed=30, n=30, num_features=2)

        result = ReturnPredictionService.train_and_predict(
            features=features,
            target_returns=targets,
            test_size_ratio=0.2,
            feature_names=["momentum", "volatility"],
        )

        assert result.feature_importance is not None
        assert set(result.feature_importance.keys()) == {"momentum", "volatility"}
        assert all(v >= 0 for v in result.feature_importance.values())

    def test_feature_importance_uses_generated_names_when_none_supplied(self):
        features, targets = _synthetic_dataset(seed=31, n=30, num_features=2)

        result = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2
        )

        assert set(result.feature_importance.keys()) == {"feature_0", "feature_1"}


class TestModelType:
    def test_default_model_type_is_xgboost(self):
        features, targets = _synthetic_dataset(seed=32)

        result = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2
        )

        assert result.model_type == "xgboost"

    def test_random_forest_model_type_produces_result_with_feature_importance(self):
        features, targets = _synthetic_dataset(seed=33, n=30)

        result = ReturnPredictionService.train_and_predict(
            features=features,
            target_returns=targets,
            test_size_ratio=0.2,
            model_type="random_forest",
        )

        assert result.model_type == "random_forest"
        assert result.feature_importance is not None
        assert not any(np.isnan(v) for v in result.predictions)

    def test_xgboost_and_random_forest_produce_different_predictions(self):
        """Genuinely different algorithm families -- proves model comparison is meaningful."""
        features, targets = _synthetic_dataset(seed=34, n=30)

        xgb_result = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2, model_type="xgboost"
        )
        rf_result = ReturnPredictionService.train_and_predict(
            features=features,
            target_returns=targets,
            test_size_ratio=0.2,
            model_type="random_forest",
        )

        assert xgb_result.predictions != rf_result.predictions

    def test_unknown_model_type_rejected(self):
        features, targets = _synthetic_dataset(seed=35)
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=features,
                target_returns=targets,
                test_size_ratio=0.2,
                model_type="lstm",
            )


class TestHyperparameterTuning:
    def test_tuning_returns_best_hyperparameters_from_grid(self):
        features, targets = _synthetic_dataset(seed=36, n=40)

        result = ReturnPredictionService.train_and_predict(
            features=features,
            target_returns=targets,
            test_size_ratio=0.2,
            model_type="xgboost",
            tune_hyperparameters=True,
        )

        assert result.best_hyperparameters is not None
        assert set(result.best_hyperparameters.keys()) == {"n_estimators", "max_depth", "learning_rate"}
        assert result.best_hyperparameters["n_estimators"] in [50, 100]

    def test_no_tuning_leaves_best_hyperparameters_none(self):
        features, targets = _synthetic_dataset(seed=37, n=30)

        result = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2
        )

        assert result.best_hyperparameters is None

    def test_tuning_with_insufficient_training_observations_rejected(self):
        """TimeSeriesSplit needs >= n_splits+1 training rows -- tiny train
        window must be rejected explicitly, not silently degrade to a
        meaningless split."""
        features, targets = _synthetic_dataset(seed=38, n=10)
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.train_and_predict(
                features=features,
                target_returns=targets,
                test_size_ratio=0.7,
                tune_hyperparameters=True,
            )

    def test_tuning_never_touches_test_set(self):
        """Proof of no leakage: tuned result's test predictions/actuals must
        still come from the exact same held-out chronological tail as the
        untuned run -- only the fitted hyperparameters differ."""
        features, targets = _synthetic_dataset(seed=39, n=40)

        untuned = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2
        )
        tuned = ReturnPredictionService.train_and_predict(
            features=features, target_returns=targets, test_size_ratio=0.2, tune_hyperparameters=True
        )

        assert tuned.actual_returns == untuned.actual_returns
        assert tuned.test_size == untuned.test_size


class TestFitAndPredictOne:
    """fit()/predict_one() -- no internal train/test split (used by walk-forward)."""

    def test_fit_accepts_small_window_below_train_and_predict_minimum(self):
        """fit() has no _MIN_OBSERVATIONS=10 floor -- walk-forward windows
        control their own minimum size separately."""
        features = [[float(i)] for i in range(5)]
        targets = [float(i) * 0.01 for i in range(5)]

        fitted = ReturnPredictionService.fit(features, targets)

        assert isinstance(fitted, FittedRegressor)
        assert fitted.feature_names is None

    def test_predict_one_returns_a_float(self):
        features, targets = _synthetic_dataset(seed=20, n=15)
        fitted = ReturnPredictionService.fit(features, targets)

        prediction = ReturnPredictionService.predict_one(fitted.fitted_model, features[0])

        assert isinstance(prediction, float)

    def test_fit_deterministic(self):
        features, targets = _synthetic_dataset(seed=21, n=15)

        fitted_a = ReturnPredictionService.fit(features, targets)
        fitted_b = ReturnPredictionService.fit(features, targets)

        pred_a = ReturnPredictionService.predict_one(fitted_a.fitted_model, features[0])
        pred_b = ReturnPredictionService.predict_one(fitted_b.fitted_model, features[0])
        assert pred_a == pred_b

    def test_fit_rejects_mismatched_lengths(self):
        features, targets = _synthetic_dataset(seed=22, n=10)
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.fit(features, targets[:-1])

    def test_fit_rejects_nan(self):
        features, targets = _synthetic_dataset(seed=23, n=10)
        features[0][0] = float("nan")
        with pytest.raises(MLDatasetValidationError):
            ReturnPredictionService.fit(features, targets)

    def test_fit_feature_names_passed_through(self):
        features, targets = _synthetic_dataset(seed=24, n=10)

        fitted = ReturnPredictionService.fit(features, targets, feature_names=["a", "b"])

        assert fitted.feature_names == ["a", "b"]
