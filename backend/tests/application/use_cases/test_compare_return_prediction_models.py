"""
Unit Tests: CompareReturnPredictionModelsUseCase
"""

import numpy as np
import pytest

from app.application.dto.ml_dto import CompareReturnPredictionModelsInput
from app.application.use_cases.compare_return_prediction_models import (
    CompareReturnPredictionModelsUseCase,
)
from app.domain.exceptions.domain_exceptions import MLDatasetValidationError


def _synthetic_dataset(seed: int, n: int = 30, num_features: int = 2):
    rng = np.random.default_rng(seed)
    X = rng.normal(0, 1, (n, num_features))
    y = 0.001 + 0.5 * X[:, 0] - 0.3 * X[:, 1] + rng.normal(0, 0.0005, n)
    return X.tolist(), y.tolist()


class TestCompareReturnPredictionModels:
    def test_default_model_types_compares_xgboost_and_random_forest(self):
        features, targets = _synthetic_dataset(seed=1)
        use_case = CompareReturnPredictionModelsUseCase()

        output = use_case.execute(
            CompareReturnPredictionModelsInput(
                features=features, target_returns=targets, test_size_ratio=0.2
            )
        )

        assert len(output.results) == 2
        assert {r.model_type for r in output.results} == {"xgboost", "random_forest"}

    def test_results_share_identical_test_set(self):
        """The comparison is only meaningful if every model is evaluated on
        the exact same chronological test rows -- proves no accidental
        per-model re-splitting."""
        features, targets = _synthetic_dataset(seed=2)
        use_case = CompareReturnPredictionModelsUseCase()

        output = use_case.execute(
            CompareReturnPredictionModelsInput(
                features=features, target_returns=targets, test_size_ratio=0.2
            )
        )

        actual_sets = [tuple(r.actual_returns) for r in output.results]
        assert actual_sets[0] == actual_sets[1]

    def test_custom_model_types_subset(self):
        features, targets = _synthetic_dataset(seed=3)
        use_case = CompareReturnPredictionModelsUseCase()

        output = use_case.execute(
            CompareReturnPredictionModelsInput(
                features=features,
                target_returns=targets,
                test_size_ratio=0.2,
                model_types=("random_forest",),
            )
        )

        assert len(output.results) == 1
        assert output.results[0].model_type == "random_forest"

    def test_unknown_model_type_rejected(self):
        features, targets = _synthetic_dataset(seed=4)
        use_case = CompareReturnPredictionModelsUseCase()

        with pytest.raises(MLDatasetValidationError):
            use_case.execute(
                CompareReturnPredictionModelsInput(
                    features=features,
                    target_returns=targets,
                    test_size_ratio=0.2,
                    model_types=("lstm",),
                )
            )

    def test_feature_names_propagated_to_every_result(self):
        features, targets = _synthetic_dataset(seed=5)
        use_case = CompareReturnPredictionModelsUseCase()

        output = use_case.execute(
            CompareReturnPredictionModelsInput(
                features=features,
                target_returns=targets,
                test_size_ratio=0.2,
                feature_names=["momentum", "volatility"],
            )
        )

        assert all(r.feature_names == ["momentum", "volatility"] for r in output.results)
