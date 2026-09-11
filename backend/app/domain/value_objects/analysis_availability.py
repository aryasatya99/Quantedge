"""
Value Object: AnalysisAvailability

Status ketersediaan hasil analisis yang bergantung pada data historis
opsional -- dipakai bersama oleh CAPM-dari-historical-data dan
Fama-French-dari-historical-data (Generic Factor Model punya
FactorStatus sendiri dengan semantik yang sedikit berbeda per-factor,
tidak dipakai ulang di sini supaya tidak ada coupling lintas domain
yang tidak perlu).
"""

from enum import Enum


class AnalysisAvailability(str, Enum):
    """Status ketersediaan satu hasil analisis berbasis data historis."""

    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
