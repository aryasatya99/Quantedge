"""
Presentation Schemas: ML Signal Engine (train & signal) Request & Response

Terpisah dari ml_schema.py (endpoint lama POST /ml/predict-direction)
supaya API contract lama TIDAK berubah sama sekali.
"""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

from app.domain.entities.ml_signal import MLSignalType
from app.domain.services.ml.ml_signal_service import DEFAULT_BUY_THRESHOLD, DEFAULT_SELL_THRESHOLD

# `allow_inf_nan=False` menolak NaN/Infinity LANGSUNG di lapisan
# schema (422 lebih cepat & lebih jelas daripada menunggu domain
# layer) -- MLDatasetValidationService di domain layer TETAP menjadi
# penjaga otoritatif (dipanggil di setiap jalur, termasuk dari
# MLWalkForwardService), jadi ini murni defense-in-depth, bukan
# satu-satunya pertahanan. Python's json.loads() menerima token
# non-standar `NaN`/`Infinity` secara default, jadi tanpa guard ini
# nilai itu akan lolos ke Pydantic sebagai float biasa.
_FinitePrice = Annotated[float, Field(allow_inf_nan=False)]

# Batas atas wajar (~20 tahun data harian) supaya payload tidak bisa
# dibuat sengaja sangat besar untuk membebani training XGBoost per
# request (DoS lewat ukuran input).
_MAX_PRICE_POINTS = 5000


class TrainMLModelRequestSchema(BaseModel):
    """Request body untuk POST /ml/train."""

    symbol: str = Field(..., max_length=20)
    prices: list[_FinitePrice] = Field(
        ...,
        min_length=120,
        max_length=_MAX_PRICE_POINTS,
        description="Deret harga close historis (minimal 120 titik)",
    )
    model_name: str = Field("xgboost_signal_v1", max_length=64)
    model_version: str = Field("1.0", max_length=32)
    test_size_ratio: float = Field(0.2, gt=0, lt=1)
    horizon: int = Field(1, ge=1, le=20, description="Berapa bar ke depan target diukur")
    buy_threshold: float = Field(DEFAULT_BUY_THRESHOLD, gt=0, le=1)
    sell_threshold: float = Field(DEFAULT_SELL_THRESHOLD, ge=0, lt=1)


class TrainMLModelResponseSchema(BaseModel):
    """Response hasil training & evaluasi model ML Signal Engine."""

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


class GenerateMLSignalRequestSchema(BaseModel):
    """Request body untuk POST /ml/signal."""

    symbol: str = Field(..., max_length=20)
    prices: list[_FinitePrice] = Field(
        ...,
        min_length=50,
        max_length=_MAX_PRICE_POINTS,
        description="Deret harga close historis terbaru (minimal 50 titik)",
    )
    model_name: str = Field("xgboost_signal_v1", max_length=64)


class GenerateMLSignalResponseSchema(BaseModel):
    """Response sinyal ML untuk satu symbol."""

    symbol: str
    signal: MLSignalType
    probability: float
    model_name: str
    model_version: str
    generated_at: datetime


class MLModelSummaryResponseSchema(BaseModel):
    """
    Satu entri model discovery (GET /ml/models) -- HANYA metadata aman
    (symbol/model_name/model_version/trained_at), TIDAK PERNAH
    menyertakan objek model terlatih, feature_columns, atau apa pun
    yang bisa mengekspos internal implementasi (lihat MLModelRecord).
    """

    symbol: str
    model_name: str
    model_version: str
    trained_at: datetime


class MLModelMetricsSchema(BaseModel):
    """Metrik evaluasi model -- bisa null jika record dibuat sebelum field ini ada, TIDAK PERNAH dikarang."""

    accuracy: float | None
    precision: float | None
    recall: float | None
    f1: float | None
    roc_auc: float | None


class MLModelParametersSchema(BaseModel):
    """Threshold BUY/SELL yang dipakai model ini -- lihat MLSignalService."""

    buy_threshold: float
    sell_threshold: float


class MLModelDetailResponseSchema(BaseModel):
    """
    Response GET /ml/models/{symbol}/{model_name} -- HANYA metadata +
    metrik aman (lihat MLModelDetailOutput), TIDAK PERNAH menyertakan
    fitted_model/feature_columns/objek Python apa pun.
    """

    symbol: str
    model_name: str
    model_version: str
    trained_at: datetime
    metrics: MLModelMetricsSchema
    parameters: MLModelParametersSchema
