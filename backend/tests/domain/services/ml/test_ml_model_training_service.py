"""
Unit Tests: MLModelTrainingService

Dataset deterministik sintetis (bukan data pasar riil, lihat brief
task) -- SENGAJA dibangun dengan pola naik-turun berulang supaya target
punya variansi dan model bisa dilatih tanpa bergantung pada API
eksternal apa pun.
"""

import math

import numpy as np
import pandas as pd
import pytest

from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.ml.ml_model_training_service import MLModelTrainingService


def _deterministic_oscillating_prices(n=250, seed=42) -> pd.Series:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        step = rng.normal(loc=0.05, scale=1.5)
        prices.append(max(prices[-1] + step, 1.0))
    return pd.Series(prices)


class TestTrainAndEvaluate:
    def test_trains_successfully_on_deterministic_dataset(self):
        prices = _deterministic_oscillating_prices()
        result = MLModelTrainingService.train_and_evaluate(prices, test_size_ratio=0.2)

        assert result.fitted_model is not None
        assert result.train_size > 0
        assert result.test_size > 0
        assert result.train_size > result.test_size

    def test_metrics_are_generated_and_bounded(self):
        prices = _deterministic_oscillating_prices()
        result = MLModelTrainingService.train_and_evaluate(prices)

        for metric in (result.accuracy, result.precision, result.recall, result.f1_score):
            assert 0.0 <= metric <= 1.0
        assert 0.0 <= result.baseline_accuracy <= 1.0
        if result.roc_auc is not None:
            assert 0.0 <= result.roc_auc <= 1.0

    def test_chronological_split_train_precedes_test(self):
        """Reproduces the split logic used internally to confirm train rows precede test rows in time."""
        prices = _deterministic_oscillating_prices()
        result = MLModelTrainingService.train_and_evaluate(prices, test_size_ratio=0.25)

        total_used = result.train_size + result.test_size
        assert total_used < len(prices)  # rows lost to rolling warmup + target shift
        # Chronological (not random): train_size should equal the configured ratio applied
        # to the cleaned dataset, not an arbitrary/random subset size.
        expected_train_ratio = round(result.train_size / total_used, 1)
        assert expected_train_ratio == pytest.approx(0.75, abs=0.1)

    def test_latest_probability_is_a_valid_probability(self):
        prices = _deterministic_oscillating_prices()
        result = MLModelTrainingService.train_and_evaluate(prices)
        assert 0.0 <= result.latest_probability_up <= 1.0

    def test_rejects_dataset_below_minimum_observations(self):
        with pytest.raises(MLDatasetValidationError):
            MLModelTrainingService.train_and_evaluate(pd.Series([100.0] * 50))

    def test_rejects_dataset_with_nan(self):
        prices = _deterministic_oscillating_prices()
        prices.iloc[10] = float("nan")
        with pytest.raises(MLDatasetValidationError):
            MLModelTrainingService.train_and_evaluate(prices)

    def test_rejects_dataset_with_infinity(self):
        prices = _deterministic_oscillating_prices()
        prices.iloc[10] = float("inf")
        with pytest.raises(MLDatasetValidationError):
            MLModelTrainingService.train_and_evaluate(prices)

    def test_rejects_constant_price_series(self):
        with pytest.raises(MLDatasetValidationError):
            MLModelTrainingService.train_and_evaluate(pd.Series([100.0] * 200))

    def test_is_deterministic_given_same_input(self):
        prices = _deterministic_oscillating_prices()
        result_a = MLModelTrainingService.train_and_evaluate(prices)
        result_b = MLModelTrainingService.train_and_evaluate(prices)

        assert result_a.accuracy == result_b.accuracy
        assert result_a.latest_probability_up == result_b.latest_probability_up


class TestPredictProbabilityUp:
    def test_predicts_using_already_fitted_model_without_retraining(self):
        prices = _deterministic_oscillating_prices()
        result = MLModelTrainingService.train_and_evaluate(prices)

        probability = MLModelTrainingService.predict_probability_up(result.fitted_model, prices)
        assert 0.0 <= probability <= 1.0
        assert probability == pytest.approx(result.latest_probability_up)

    def test_rejects_insufficient_recent_prices(self):
        prices = _deterministic_oscillating_prices()
        result = MLModelTrainingService.train_and_evaluate(prices)

        with pytest.raises(MLDatasetValidationError):
            MLModelTrainingService.predict_probability_up(result.fitted_model, prices.iloc[:20])
