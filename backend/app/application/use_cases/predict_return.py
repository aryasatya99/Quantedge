"""
Use Case: PredictReturnUseCase
"""

from app.application.dto.ml_dto import PredictReturnInput, PredictReturnOutput
from app.domain.services.ml.return_prediction_service import ReturnPredictionService


class PredictReturnUseCase:
    """Use case untuk melatih dan mengevaluasi model regresi prediksi return."""

    def execute(self, input_data: PredictReturnInput) -> PredictReturnOutput:
        result = ReturnPredictionService.train_and_predict(
            features=input_data.features,
            target_returns=input_data.target_returns,
            test_size_ratio=input_data.test_size_ratio,
            feature_names=input_data.feature_names,
            model_type=input_data.model_type,
            tune_hyperparameters=input_data.tune_hyperparameters,
        )

        return PredictReturnOutput(
            predictions=result.predictions,
            actual_returns=result.actual_returns,
            mse=result.mse,
            rmse=result.rmse,
            mae=result.mae,
            r_squared=result.r_squared,
            train_size=result.train_size,
            test_size=result.test_size,
            feature_names=result.feature_names,
            model_type=result.model_type,
            feature_importance=result.feature_importance,
            best_hyperparameters=result.best_hyperparameters,
        )
