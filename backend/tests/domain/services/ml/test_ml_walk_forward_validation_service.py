"""
Unit Tests: MLWalkForwardValidationService
"""

import pytest

from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.ml.ml_dataset_validation_service import MIN_OBSERVATIONS
from app.domain.services.ml.ml_walk_forward_validation_service import (
    MLWalkForwardValidationService,
)


def _validate(**overrides):
    params = {
        "prices_len": 200,
        "training_window": 130,
        "prediction_horizon": 1,
        "retrain_every": 20,
        "min_training_observations": MIN_OBSERVATIONS,
        "window_mode": "rolling",
    }
    params.update(overrides)
    MLWalkForwardValidationService.validate_parameters(**params)


class TestValidateParameters:
    def test_accepts_valid_configuration(self):
        _validate()

    def test_rejects_empty_dataset(self):
        with pytest.raises(MLDatasetValidationError, match="kosong"):
            _validate(prices_len=0)

    def test_rejects_zero_training_window(self):
        with pytest.raises(MLDatasetValidationError, match="training_window"):
            _validate(training_window=0)

    def test_rejects_negative_training_window(self):
        with pytest.raises(MLDatasetValidationError, match="training_window"):
            _validate(training_window=-10)

    def test_rejects_zero_prediction_horizon(self):
        with pytest.raises(MLDatasetValidationError, match="prediction_horizon"):
            _validate(prediction_horizon=0)

    def test_rejects_zero_retrain_every(self):
        with pytest.raises(MLDatasetValidationError, match="retrain_every"):
            _validate(retrain_every=0)

    def test_rejects_invalid_window_mode(self):
        with pytest.raises(MLDatasetValidationError, match="window_mode"):
            _validate(window_mode="lookahead")

    def test_rejects_training_window_below_min_observations(self):
        with pytest.raises(MLDatasetValidationError, match="min_training_observations"):
            _validate(training_window=50, min_training_observations=MIN_OBSERVATIONS)

    def test_rejects_min_training_observations_below_global_minimum(self):
        with pytest.raises(MLDatasetValidationError, match="batas minimum global"):
            _validate(training_window=130, min_training_observations=10)

    def test_rejects_insufficient_total_observations(self):
        with pytest.raises(MLDatasetValidationError, match="observasi"):
            _validate(prices_len=130, training_window=130)

    def test_rejects_prediction_horizon_larger_than_available_data(self):
        """Only 5 rows of out-of-sample room after training_window, horizon=10 -- no prediction could ever be evaluated."""
        with pytest.raises(MLDatasetValidationError, match="terlalu besar"):
            _validate(prices_len=135, training_window=130, prediction_horizon=10)

    def test_accepts_horizon_that_leaves_exactly_one_evaluable_prediction(self):
        _validate(prices_len=132, training_window=130, prediction_horizon=1)
