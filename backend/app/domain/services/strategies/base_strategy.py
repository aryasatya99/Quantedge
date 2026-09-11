"""
Domain Service: Strategy (Abstract Base Class)

Kontrak abstrak untuk seluruh strategi trading. Setiap strategi hanya
bertanggung jawab men-generate SINYAL (1 = long, 0 = flat/tidak posisi,
-1 = short) berdasarkan data harga historis -- TIDAK bertanggung jawab
mensimulasikan eksekusi/P&L, itu tugas BacktestingService terpisah.

Pemisahan ini (Strategy Pattern) memungkinkan strategi baru ditambahkan
tanpa mengubah logic simulasi portfolio sama sekali.
"""

from abc import ABC, abstractmethod

import pandas as pd


class Strategy(ABC):
    """Kontrak abstrak untuk strategi trading yang menghasilkan sinyal posisi."""

    @abstractmethod
    def generate_signals(self, prices: pd.Series) -> pd.Series:
        """
        Menghasilkan sinyal posisi (1=long, 0=flat, -1=short) untuk setiap
        titik waktu berdasarkan data harga historis.

        PENTING: sinyal di index [i] HARUS hanya menggunakan informasi
        yang tersedia SAMPAI index [i] (tidak boleh melihat ke depan).
        Eksekusi sinyal ini akan di-shift oleh BacktestingService untuk
        mencegah look-ahead bias.
        """
        raise NotImplementedError
