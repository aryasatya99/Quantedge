"""
Domain Entities: Generic Factor Model

Infrastruktur analisis faktor GENERIK (Market/Size/Value/Momentum/
Quality/Low Volatility) -- TERPISAH dari FamaFrenchService (Fama-French
3-Factor tetap sebagai model spesialis sendiri, tidak digantikan).

Whitelist ketat (FactorId enum) -- TIDAK ADA jalur untuk formula/kode
arbitrer. Setiap factor exposure dihitung dari deret return historis
yang DISEDIAKAN CALLER (persis pola CAPM/Fama-French yang sudah ada --
aplikasi ini tidak menyimpan deret harga/return historis apa pun).
Jika return factor tertentu tidak disediakan, exposure-nya SENGAJA
None dengan status UNAVAILABLE + alasan, bukan angka yang dikarang.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class FactorId(str, Enum):
    """Whitelist factor generik yang didukung -- TIDAK BISA diperluas via request user."""

    MARKET = "MARKET"
    SIZE = "SIZE"
    VALUE = "VALUE"
    MOMENTUM = "MOMENTUM"
    QUALITY = "QUALITY"
    LOW_VOLATILITY = "LOW_VOLATILITY"


class FactorStatus(str, Enum):
    """Status ketersediaan hasil kalkulasi satu factor."""

    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True)
class FactorDefinition:
    """Deskripsi statis satu factor dalam whitelist (untuk GET /factors/available)."""

    factor_id: FactorId
    name: str
    description: str
    category: str


@dataclass(frozen=True)
class FactorExposure:
    """Hasil analisis satu factor terhadap portfolio user."""

    factor_id: FactorId
    name: str
    status: FactorStatus
    exposure: float | None
    contribution: float | None
    reason: str | None


@dataclass(frozen=True)
class FactorModelResult:
    """Hasil lengkap analisis Generic Factor Model untuk satu portfolio user."""

    portfolio_value: float
    factors: list[FactorExposure]
    total_factor_contribution: float
    explanation: str
    generated_at: datetime


# Whitelist statis -- SATU-SATUNYA sumber kebenaran factor yang didukung.
# Menambah factor baru WAJIB lewat perubahan kode ini (deploy baru),
# TIDAK BISA lewat request/payload user dalam bentuk apa pun.
FACTOR_CATALOG: list[FactorDefinition] = [
    FactorDefinition(
        factor_id=FactorId.MARKET,
        name="Market",
        description="Sensitivitas return portfolio terhadap return pasar secara keseluruhan.",
        category="Systematic",
    ),
    FactorDefinition(
        factor_id=FactorId.SIZE,
        name="Size",
        description="Eksposur terhadap perbedaan return saham kapitalisasi kecil vs besar (mirip SMB Fama-French).",
        category="Style",
    ),
    FactorDefinition(
        factor_id=FactorId.VALUE,
        name="Value",
        description="Eksposur terhadap perbedaan return saham value vs growth (mirip HML Fama-French).",
        category="Style",
    ),
    FactorDefinition(
        factor_id=FactorId.MOMENTUM,
        name="Momentum",
        description="Eksposur terhadap tren harga jangka pendek-menengah (saham yang baru naik cenderung terus naik).",
        category="Style",
    ),
    FactorDefinition(
        factor_id=FactorId.QUALITY,
        name="Quality",
        description="Eksposur terhadap kualitas fundamental perusahaan (profitabilitas, stabilitas earnings).",
        category="Style",
    ),
    FactorDefinition(
        factor_id=FactorId.LOW_VOLATILITY,
        name="Low Volatility",
        description="Eksposur terhadap saham dengan volatilitas historis rendah dibanding pasar.",
        category="Style",
    ),
]

FACTOR_CATALOG_BY_ID: dict[FactorId, FactorDefinition] = {f.factor_id: f for f in FACTOR_CATALOG}
