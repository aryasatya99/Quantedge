"""
Domain Entity: MLStrategyContext

Snapshot ML SEKALI-JADI (bukan deret per-bar) yang dipakai
StrategyConditionEvaluatorService untuk me-resolve operand ML_SIGNAL/
ML_PROBABILITY -- dihasilkan oleh GenerateMLSignalUseCase yang SUDAH
ADA (ML Signal Engine tetap satu-satunya sumber kebenaran untuk
feature engineering/inference/probability), lalu diteruskan APA ADANYA
ke sini.

KETERBATASAN YANG DISENGAJA -- SINYAL STATIS, BUKAN PER-BAR:
Sama seperti MLSignalStrategyAdapter, context ini adalah SATU snapshot
sinyal (dari titik prediksi "sekarang") yang diterapkan SERAGAM ke
seluruh evaluasi condition sepanjang rentang backtest -- BUKAN
walk-forward retraining per-bar (itu di luar cakupan integrasi ini,
lihat RunMLWalkForwardBacktestUseCase untuk itu). Backtest yang
memakai ML_SIGNAL/ML_PROBABILITY HARUS dibaca sebagai "bagaimana
strategi ini berkinerja jika sinyal ML SAAT INI berlaku sepanjang
periode", bukan simulasi model yang berubah dari waktu ke waktu.
"""

from dataclasses import dataclass

from app.domain.entities.ml_signal import MLSignalType


@dataclass(frozen=True)
class MLStrategyContext:
    """Snapshot sinyal ML untuk evaluasi condition ML_SIGNAL/ML_PROBABILITY."""

    signal: MLSignalType
    probability_up: float
    model_name: str
