"""
Use Case: CompareReturnPredictionModelsUseCase

Milestone 13 -- perbandingan ANTAR-ALGORITMA (mis. xgboost vs
random_forest) yang genuinely BEDA dari StrategyComparisonService yang
sudah ada (membandingkan performa strategy backtest ML vs baseline,
level P&L) -- di sini yang dibandingkan adalah METRIK PREDIKTIF model
(MSE/RMSE/MAE/R^2) pada features (X)/target_returns (y)/
test_size_ratio yang IDENTIK, supaya perbandingan benar-benar apple-to-
apple (SAMA PERSIS prinsip yang sudah didokumentasikan
StrategyComparisonService: kedua sisi HARUS memakai data yang sama).

TIDAK ADA engine ML baru -- setiap model dilatih & dievaluasi lewat
ReturnPredictionService.train_and_predict() yang SUDAH ADA (APA
ADANYA), dipanggil berulang kali (sekali per model_type) secara
SEKUENSIAL (bukan asyncio.gather -- ini murni CPU-bound sync code,
tidak menyentuh AsyncSession sama sekali, tapi tetap sekuensial demi
kesederhanaan & determinisme urutan hasil).
"""

from app.application.dto.ml_dto import (
    CompareReturnPredictionModelsInput,
    CompareReturnPredictionModelsOutput,
    PredictReturnInput,
)
from app.application.use_cases.predict_return import PredictReturnUseCase


class CompareReturnPredictionModelsUseCase:
    """Use case untuk melatih & membandingkan beberapa algoritma regresi return pada data identik."""

    def __init__(self, predict_return_use_case: PredictReturnUseCase | None = None) -> None:
        self._predict_return_use_case = predict_return_use_case or PredictReturnUseCase()

    def execute(
        self, input_data: CompareReturnPredictionModelsInput
    ) -> CompareReturnPredictionModelsOutput:
        results = [
            self._predict_return_use_case.execute(
                PredictReturnInput(
                    features=input_data.features,
                    target_returns=input_data.target_returns,
                    test_size_ratio=input_data.test_size_ratio,
                    feature_names=input_data.feature_names,
                    model_type=model_type,
                    tune_hyperparameters=input_data.tune_hyperparameters,
                )
            )
            for model_type in input_data.model_types
        ]

        return CompareReturnPredictionModelsOutput(results=results)
