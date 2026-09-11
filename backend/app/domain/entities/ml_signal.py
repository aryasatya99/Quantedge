"""
Domain Entities: MLSignal, MLModelRecord

MLSignal adalah hasil akhir yang dikonsumsi caller (router/Strategy
Adapter) -- probability SELALU dikomunikasikan sebagai probabilitas
model, BUKAN kepastian (lihat MLSignalService).

MLModelRecord adalah unit persistensi di MLModelRepository.
`fitted_model` SENGAJA bertipe `object` (opaque) -- domain layer TIDAK
BOLEH tahu bahwa isinya XGBClassifier atau library ML apa pun, hanya
infrastructure yang boleh membuka/memanggilnya (lihat
InMemoryMLModelRepository & MLModelTrainingService).
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class MLSignalType(str, Enum):
    """Sinyal arah yang dihasilkan ML Signal Engine untuk satu symbol."""

    BUY = "BUY"
    HOLD = "HOLD"
    SELL = "SELL"


@dataclass(frozen=True)
class MLSignal:
    """Sinyal ML untuk satu symbol pada satu titik waktu -- lihat MLSignalService."""

    symbol: str
    signal: MLSignalType
    probability: float
    model_name: str
    model_version: str
    generated_at: datetime


@dataclass(frozen=True)
class MLModelRecord:
    """
    Satu model terlatih yang tersimpan di MLModelRepository, kunci
    unik per (symbol, model_name) -- training ulang untuk pasangan yang
    sama MENIMPA record lama (hanya model TERBARU per symbol yang
    dipakai untuk generate sinyal, konsisten dengan alur "retrain
    lalu predict" yang standar untuk model ML, bukan model registry
    bervers banyak).

    Metrik evaluasi (accuracy/precision/recall/f1_score/roc_auc)
    SENGAJA disimpan di sini (bukan hanya dikembalikan sekali lewat
    TrainMLModelOutput lalu dibuang) supaya GetMLModelDetailUseCase
    bisa melaporkan metrik JUJUR dari training yang SUDAH terjadi --
    TIDAK PERNAH mengarang ulang/menghitung ulang metrik. Default None
    HANYA untuk kompatibilitas record lama/test fixture yang dibuat
    sebelum field ini ada -- TrainMLModelUseCase SELALU mengisinya.
    """

    symbol: str
    model_name: str
    model_version: str
    fitted_model: object
    feature_columns: list[str]
    trained_at: datetime
    buy_threshold: float
    sell_threshold: float
    accuracy: float | None = None
    precision: float | None = None
    recall: float | None = None
    f1_score: float | None = None
    roc_auc: float | None = None
