"""
Application DTOs untuk ML Prediction Use Case
"""

from dataclasses import dataclass
from datetime import date

from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class PredictPriceDirectionInput:
    """Input untuk PredictPriceDirectionUseCase."""

    prices: list[float]
    test_size_ratio: float


@dataclass(frozen=True)
class PredictPriceDirectionOutput:
    """Output hasil training dan evaluasi model."""

    accuracy: float
    precision: float
    recall: float
    baseline_accuracy: float
    feature_importance: dict[str, float]
    train_size: int
    test_size: int
    latest_prediction: int
    latest_prediction_probability: float


@dataclass(frozen=True)
class PredictReturnInput:
    """
    Input untuk PredictReturnUseCase -- features (X) & target_returns
    (y) disediakan LANGSUNG oleh caller (raw-array, TIDAK ADA feature
    engineering di sini), lihat ReturnPredictionService.
    """

    features: list[list[float]]
    target_returns: list[float]
    test_size_ratio: float
    feature_names: list[str] | None = None
    # Milestone 13 -- lihat ReturnPredictionService untuk daftar
    # model_type yang didukung ("xgboost"/"random_forest") dan
    # semantik tune_hyperparameters (TimeSeriesSplit, TIDAK PERNAH
    # random K-fold).
    model_type: str = "xgboost"
    tune_hyperparameters: bool = False


@dataclass(frozen=True)
class PredictReturnOutput:
    """Output hasil training & evaluasi out-of-sample model regresi return."""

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


@dataclass(frozen=True)
class PredictReturnFromHistoricalDataInput:
    """
    Input untuk PredictReturnFromHistoricalDataUseCase -- symbol +
    rentang tanggal (bukan features/target_returns mentah). Fitur
    (X) dibangun lewat SignalFeatureEngineeringService.build_features
    (SUDAH ADA, dipakai ML Signal Engine, backward-looking murni --
    lihat use case) dan target (y) adalah CONTINUOUS future return
    (`price[t+horizon]/price[t] - 1`, BUKAN label biner classification
    SignalFeatureEngineeringService.build_target) -- lihat use case
    untuk penjelasan lengkap.
    """

    symbol: str
    start_date: date
    end_date: date
    prediction_horizon: int = 1
    test_size_ratio: float = 0.2
    model_type: str = "xgboost"
    tune_hyperparameters: bool = False


@dataclass(frozen=True)
class PredictReturnFromHistoricalDataOutput:
    """
    Output PredictReturnFromHistoricalDataUseCase -- pola
    status/result/reason/observations_used yang SAMA PERSIS dengan
    CAPM/Fama-French/Research historical-data use case yang sudah ada.
    """

    status: AnalysisAvailability
    result: PredictReturnOutput | None
    reason: str | None
    observations_used: int


# Default model_types dibandingkan -- KEDUA algoritma yang ada
# (Milestone 13): xgboost (boosting) vs random_forest (bagging), lihat
# ReturnPredictionService untuk daftar model_type yang didukung.
DEFAULT_COMPARISON_MODEL_TYPES: tuple[str, ...] = ("xgboost", "random_forest")


@dataclass(frozen=True)
class CompareReturnPredictionModelsInput:
    """
    Input untuk CompareReturnPredictionModelsUseCase -- MEMBANDINGKAN
    beberapa algoritma (mis. xgboost vs random_forest) pada features
    (X)/target_returns (y) & split yang IDENTIK (SAMA PERSIS prinsip
    StrategyComparisonService: kedua sisi perbandingan HARUS memakai
    data/split yang sama supaya metrik benar-benar comparable) --
    BUKAN duplikasi StrategyComparisonService (yang membandingkan
    strategy P&L, bukan algoritma model).
    """

    features: list[list[float]]
    target_returns: list[float]
    test_size_ratio: float
    feature_names: list[str] | None = None
    model_types: tuple[str, ...] = DEFAULT_COMPARISON_MODEL_TYPES
    tune_hyperparameters: bool = False


@dataclass(frozen=True)
class CompareReturnPredictionModelsOutput:
    """Satu PredictReturnOutput per model_type, dilatih & dievaluasi pada split yang identik."""

    results: list[PredictReturnOutput]


@dataclass(frozen=True)
class CompareReturnPredictionModelsFromHistoricalDataInput:
    """SAMA PERSIS PredictReturnFromHistoricalDataInput, kecuali model_types (jamak, bukan tunggal)."""

    symbol: str
    start_date: date
    end_date: date
    prediction_horizon: int = 1
    test_size_ratio: float = 0.2
    model_types: tuple[str, ...] = DEFAULT_COMPARISON_MODEL_TYPES
    tune_hyperparameters: bool = False


@dataclass(frozen=True)
class CompareReturnPredictionModelsFromHistoricalDataOutput:
    """Pola status/result/reason/observations_used SAMA PERSIS use case historical-data lain."""

    status: AnalysisAvailability
    result: CompareReturnPredictionModelsOutput | None
    reason: str | None
    observations_used: int
