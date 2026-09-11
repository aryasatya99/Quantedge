"""
Domain Entity: ReturnPredictionWalkForwardPrediction

Satu prediksi out-of-sample dari ReturnPredictionWalkForwardService --
SAMA PERSIS pola MLWalkForwardPrediction (klasifikasi), tapi
`predicted_return`/`actual_return` bernilai KONTINU (bukan arah biner
naik/turun). `prediction_index` adalah posisi INTEGER di deret harga
(bukan tanggal kalender) -- konsisten dengan MLWalkForwardPrediction.

`actual_return` bernilai None kalau observasi masa depan yang
dibutuhkan untuk mengevaluasi prediksi ini belum tersedia di dataset
yang diberikan (mis. prediksi di titik-titik terakhir deret harga) --
TIDAK PERNAH diisi dengan nilai palsu.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ReturnPredictionWalkForwardPrediction:
    """Satu prediksi return kontinu out-of-sample walk-forward untuk satu titik waktu (index)."""

    prediction_index: int
    predicted_return: float
    actual_return: float | None
    training_start_index: int
    training_end_index: int
