"""
Domain Entity: MLWalkForwardPrediction

Satu prediksi out-of-sample dari MLWalkForwardService. `prediction_index`
adalah posisi INTEGER di deret harga (bukan tanggal kalender) --
arsitektur ML Signal Engine saat ini bekerja di atas array harga close
polos (lihat SignalFeatureEngineeringService), tidak ada tanggal per
titik data, jadi index posisi adalah satuan waktu yang paling jujur
untuk dilaporkan di sini (SENGAJA tidak berpura-pura punya tanggal
kalender yang tidak pernah diberikan caller).

`actual_direction`/`correct` bernilai None kalau observasi masa depan
yang dibutuhkan untuk mengevaluasi prediksi ini belum tersedia di
dataset yang diberikan (mis. prediksi di titik-titik terakhir deret
harga) -- TIDAK PERNAH diisi dengan nilai palsu.
"""

from dataclasses import dataclass

from app.domain.entities.ml_signal import MLSignalType


@dataclass(frozen=True)
class MLWalkForwardPrediction:
    """Satu prediksi out-of-sample walk-forward untuk satu titik waktu (index)."""

    prediction_index: int
    symbol: str
    predicted_signal: MLSignalType
    predicted_probability: float
    actual_direction: int | None
    correct: bool | None
    model_name: str
    model_version: str
    training_start_index: int
    training_end_index: int
