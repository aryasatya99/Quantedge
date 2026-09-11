"""
Presentation Schemas: ML Prediction Request & Response
"""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.domain.value_objects.analysis_availability import AnalysisAvailability

_MAX_OBSERVATIONS = 5000
_FiniteValue = Annotated[float, Field(allow_inf_nan=False)]
# Milestone 13 -- lihat ReturnPredictionService._SUPPORTED_MODEL_TYPES.
ModelType = Literal["xgboost", "random_forest"]


class PredictPriceDirectionRequestSchema(BaseModel):
    """Request body untuk POST /ml/predict-direction."""

    prices: list[float] = Field(..., min_length=100, description="Array harga historis (minimal 100 titik)")
    test_size_ratio: float = Field(0.2, gt=0, lt=1)


class PredictPriceDirectionResponseSchema(BaseModel):
    """Response hasil training dan evaluasi model."""

    accuracy: float
    precision: float
    recall: float
    baseline_accuracy: float
    feature_importance: dict[str, float]
    train_size: int
    test_size: int
    latest_prediction: int
    latest_prediction_probability: float


class PredictReturnRequestSchema(BaseModel):
    """
    Request body untuk POST /ml/return-prediction -- features (X) &
    target_returns (y) disediakan LANGSUNG oleh caller (raw-array,
    TIDAK ADA feature engineering/fetch data historis di sini).
    """

    features: list[list[_FiniteValue]] = Field(
        ...,
        min_length=10,
        max_length=_MAX_OBSERVATIONS,
        description="Matriks fitur: baris=observasi kronologis, kolom=fitur.",
    )
    target_returns: list[_FiniteValue] = Field(
        ...,
        min_length=10,
        max_length=_MAX_OBSERVATIONS,
        description="Return aktual per observasi, HARUS berjumlah baris yang sama dengan features.",
    )
    test_size_ratio: float = Field(0.2, gt=0, lt=1)
    feature_names: list[str] | None = Field(
        None, description="Opsional -- nama tiap kolom fitur, HARUS berjumlah sama dengan kolom features."
    )
    model_type: ModelType = Field(
        "xgboost", description="Algoritma regresi -- 'xgboost' (default) atau 'random_forest'."
    )
    tune_hyperparameters: bool = Field(
        False,
        description=(
            "Kalau True, mencari hyperparameter terbaik lewat TimeSeriesSplit pada porsi "
            "training SAJA (TIDAK PERNAH menyentuh test set) -- lihat ReturnPredictionService."
        ),
    )


class PredictReturnResponseSchema(BaseModel):
    """Response hasil training & evaluasi out-of-sample model regresi return."""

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
    feature_importance: dict[str, float] | None = None
    best_hyperparameters: dict[str, object] | None = None


class PredictReturnHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /ml/return-prediction/historical -- symbol +
    rentang tanggal (bukan features/target_returns mentah). Fitur
    dibangun dari SignalFeatureEngineeringService (SUDAH ADA, dipakai ML
    Signal Engine) dan target adalah continuous future return -- lihat
    PredictReturnFromHistoricalDataUseCase.
    """

    symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    prediction_horizon: int = Field(1, gt=0, le=252)
    test_size_ratio: float = Field(0.2, gt=0, lt=1)
    model_type: ModelType = "xgboost"
    tune_hyperparameters: bool = False


class PredictReturnHistoricalResponseSchema(BaseModel):
    """Response POST /ml/return-prediction/historical."""

    status: AnalysisAvailability
    result: PredictReturnResponseSchema | None
    reason: str | None
    observations_used: int


class CompareReturnPredictionModelsRequestSchema(BaseModel):
    """
    Request body untuk POST /ml/return-prediction/model-comparison --
    membandingkan BEBERAPA algoritma (mis. xgboost vs random_forest)
    pada features (X)/target_returns (y)/split yang IDENTIK. TIDAK
    diduplikasi dengan POST /ml/return-prediction/compare (yang
    membandingkan strategy backtest P&L, bukan metrik prediktif
    algoritma).
    """

    features: list[list[_FiniteValue]] = Field(
        ..., min_length=10, max_length=_MAX_OBSERVATIONS
    )
    target_returns: list[_FiniteValue] = Field(
        ..., min_length=10, max_length=_MAX_OBSERVATIONS
    )
    test_size_ratio: float = Field(0.2, gt=0, lt=1)
    feature_names: list[str] | None = None
    model_types: list[ModelType] = Field(
        default_factory=lambda: ["xgboost", "random_forest"],
        min_length=1,
        description="Algoritma yang dibandingkan -- masing-masing dilatih & dievaluasi pada split yang identik.",
    )
    tune_hyperparameters: bool = False


class CompareReturnPredictionModelsResponseSchema(BaseModel):
    """Response POST /ml/return-prediction/model-comparison -- satu hasil per model_type."""

    results: list[PredictReturnResponseSchema]


class CompareReturnPredictionModelsHistoricalRequestSchema(BaseModel):
    """Request body untuk POST /ml/return-prediction/model-comparison/historical."""

    symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    prediction_horizon: int = Field(1, gt=0, le=252)
    test_size_ratio: float = Field(0.2, gt=0, lt=1)
    model_types: list[ModelType] = Field(
        default_factory=lambda: ["xgboost", "random_forest"], min_length=1
    )
    tune_hyperparameters: bool = False


class CompareReturnPredictionModelsHistoricalResponseSchema(BaseModel):
    """Response POST /ml/return-prediction/model-comparison/historical."""

    status: AnalysisAvailability
    result: CompareReturnPredictionModelsResponseSchema | None
    reason: str | None
    observations_used: int
