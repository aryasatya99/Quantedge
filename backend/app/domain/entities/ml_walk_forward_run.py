"""
Domain Entity: MLWalkForwardRun

Satu run walk-forward backtest yang DISIMPAN atas nama seorang user --
berbeda dari MLWalkForwardResult (hasil sekali-pakai dari
MLWalkForwardService/RunMLWalkForwardBacktestUseCase, tidak pernah
disimpan). Entity ini HANYA menyimpan hasil (metrik + equity curve),
BUKAN model ML terlatih itu sendiri -- tidak ada objek Python
opaque/pickle di sini sama sekali, seluruh field adalah data
terstruktur (string/angka/list angka), konsisten dengan
StrategyDefinition (entry_rule/exit_rule tersimpan sebagai struktur
deklaratif, bukan kode yang dieksekusi).
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class MLWalkForwardRun:
    """Hasil walk-forward backtest yang tersimpan, milik satu user."""

    id: uuid.UUID
    user_id: uuid.UUID
    symbol: str
    window_mode: str
    training_window: int
    prediction_horizon: int
    retrain_every: int
    status: AnalysisAvailability
    reason: str | None
    observations_used: int
    num_predictions: int
    num_evaluable_predictions: int
    ml_accuracy: float | None
    ml_precision: float | None
    ml_recall: float | None
    ml_f1_score: float | None
    ml_roc_auc: float | None
    total_return: float | None
    annualized_return: float | None
    annualized_volatility: float | None
    sharpe_ratio: float | None
    max_drawdown: float | None
    num_trades: int | None
    win_rate: float | None
    equity_curve: list[float] | None
    created_at: datetime
