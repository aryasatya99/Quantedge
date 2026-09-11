"""
Use Case: PredictPriceDirectionUseCase
"""

import pandas as pd

from app.application.dto.ml_dto import (
    PredictPriceDirectionInput,
    PredictPriceDirectionOutput,
)
from app.domain.services.ml.price_prediction_service import PricePredictionService


class PredictPriceDirectionUseCase:
    """Use case untuk melatih dan mengevaluasi model prediksi arah harga."""

    def execute(self, input_data: PredictPriceDirectionInput) -> PredictPriceDirectionOutput:
        prices = pd.Series(input_data.prices)
        result = PricePredictionService.train_and_evaluate(
            prices=prices,
            test_size_ratio=input_data.test_size_ratio,
        )

        return PredictPriceDirectionOutput(
            accuracy=result.accuracy,
            precision=result.precision,
            recall=result.recall,
            baseline_accuracy=result.baseline_accuracy,
            feature_importance=result.feature_importance,
            train_size=result.train_size,
            test_size=result.test_size,
            latest_prediction=result.latest_prediction,
            latest_prediction_probability=result.latest_prediction_probability,
        )
