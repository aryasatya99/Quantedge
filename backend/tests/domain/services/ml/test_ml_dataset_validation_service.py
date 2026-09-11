"""
Unit Tests: MLDatasetValidationService
"""

import math

import pandas as pd
import pytest

from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.ml.ml_dataset_validation_service import (
    MIN_OBSERVATIONS,
    MLDatasetValidationService,
)


def _valid_prices(n=MIN_OBSERVATIONS) -> pd.Series:
    return pd.Series([100.0 + i * 0.3 for i in range(n)])


class TestValidatePrices:
    def test_accepts_valid_series(self):
        MLDatasetValidationService.validate_prices(_valid_prices())

    def test_rejects_empty_series(self):
        with pytest.raises(MLDatasetValidationError, match="kosong"):
            MLDatasetValidationService.validate_prices(pd.Series([], dtype=float))

    def test_rejects_insufficient_observations(self):
        with pytest.raises(MLDatasetValidationError, match=str(MIN_OBSERVATIONS)):
            MLDatasetValidationService.validate_prices(_valid_prices(MIN_OBSERVATIONS - 1))

    def test_rejects_nan(self):
        prices = _valid_prices()
        prices.iloc[5] = float("nan")
        with pytest.raises(MLDatasetValidationError, match="NaN"):
            MLDatasetValidationService.validate_prices(prices)

    def test_rejects_infinity(self):
        prices = _valid_prices()
        prices.iloc[5] = float("inf")
        with pytest.raises(MLDatasetValidationError, match="Infinity"):
            MLDatasetValidationService.validate_prices(prices)

    def test_rejects_zero_price(self):
        prices = _valid_prices()
        prices.iloc[5] = 0.0
        with pytest.raises(MLDatasetValidationError, match="positif"):
            MLDatasetValidationService.validate_prices(prices)

    def test_rejects_negative_price(self):
        prices = _valid_prices()
        prices.iloc[5] = -10.0
        with pytest.raises(MLDatasetValidationError):
            MLDatasetValidationService.validate_prices(prices)

    def test_rejects_constant_series(self):
        prices = pd.Series([100.0] * MIN_OBSERVATIONS)
        with pytest.raises(MLDatasetValidationError, match="konstan"):
            MLDatasetValidationService.validate_prices(prices)


class TestValidateTrainingDataset:
    def _valid_dataset(self, n=40) -> pd.DataFrame:
        df = pd.DataFrame({"feature_a": [float(i) for i in range(n)]})
        df["target"] = [i % 2 for i in range(n)]
        return df

    def test_accepts_valid_dataset(self):
        MLDatasetValidationService.validate_training_dataset(self._valid_dataset(), "target")

    def test_rejects_too_few_observations(self):
        with pytest.raises(MLDatasetValidationError, match="observasi valid"):
            MLDatasetValidationService.validate_training_dataset(self._valid_dataset(10), "target")

    def test_rejects_constant_target(self):
        df = self._valid_dataset()
        df["target"] = 1
        with pytest.raises(MLDatasetValidationError, match="satu kelas"):
            MLDatasetValidationService.validate_training_dataset(df, "target")

    def test_rejects_nan_in_features(self):
        df = self._valid_dataset()
        df.loc[3, "feature_a"] = float("nan")
        with pytest.raises(MLDatasetValidationError, match="NaN"):
            MLDatasetValidationService.validate_training_dataset(df, "target")

    def test_rejects_infinity_in_features(self):
        df = self._valid_dataset()
        df.loc[3, "feature_a"] = float("inf")
        with pytest.raises(MLDatasetValidationError, match="Infinity"):
            MLDatasetValidationService.validate_training_dataset(df, "target")
