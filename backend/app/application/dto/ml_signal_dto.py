"""
Application DTOs untuk ML Signal Engine Use Cases (train & generate signal)
"""

from dataclasses import dataclass
from datetime import datetime

from app.domain.entities.ml_signal import MLSignalType
from app.domain.services.ml.ml_signal_service import DEFAULT_BUY_THRESHOLD, DEFAULT_SELL_THRESHOLD


@dataclass(frozen=True)
class TrainMLModelInput:
    """Input untuk TrainMLModelUseCase."""

    symbol: str
    prices: list[float]
    model_name: str = "xgboost_signal_v1"
    model_version: str = "1.0"
    test_size_ratio: float = 0.2
    horizon: int = 1
    buy_threshold: float = DEFAULT_BUY_THRESHOLD
    sell_threshold: float = DEFAULT_SELL_THRESHOLD


@dataclass(frozen=True)
class TrainMLModelOutput:
    """Output hasil training & evaluasi model ML Signal Engine."""

    symbol: str
    model_name: str
    model_version: str
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    roc_auc: float | None
    baseline_accuracy: float
    train_size: int
    test_size: int
    trained_at: datetime


@dataclass(frozen=True)
class GenerateMLSignalInput:
    """Input untuk GenerateMLSignalUseCase."""

    symbol: str
    prices: list[float]
    model_name: str = "xgboost_signal_v1"


@dataclass(frozen=True)
class GenerateMLSignalOutput:
    """Output sinyal ML untuk satu symbol -- lihat MLSignal."""

    symbol: str
    signal: MLSignalType
    probability: float
    model_name: str
    model_version: str
    generated_at: datetime


@dataclass(frozen=True)
class MLModelSummaryOutput:
    """
    Metadata AMAN satu model terlatih -- TIDAK PERNAH menyertakan
    `fitted_model`/`feature_columns` (internal implementation detail,
    lihat MLModelRecord) atau objek Python apa pun, hanya string/angka
    yang aman diserialisasi ke JSON dan ditampilkan di UI.
    """

    symbol: str
    model_name: str
    model_version: str
    trained_at: datetime


@dataclass(frozen=True)
class MLModelDetailOutput:
    """
    Metadata + metrik evaluasi AMAN satu model terlatih (GET
    /ml/models/{symbol}/{model_name}) -- TIDAK PERNAH menyertakan
    `fitted_model`/`feature_columns`/objek Python apa pun, hanya
    string/angka. Metrik bisa None jika record dibuat sebelum field
    metrik ada di MLModelRecord (TIDAK PERNAH diisi nilai palsu).
    """

    symbol: str
    model_name: str
    model_version: str
    trained_at: datetime
    accuracy: float | None
    precision: float | None
    recall: float | None
    f1_score: float | None
    roc_auc: float | None
    buy_threshold: float
    sell_threshold: float
