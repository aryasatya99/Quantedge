"""
Application DTOs untuk Generic Factor Model Use Cases
"""

import uuid
from dataclasses import dataclass
from datetime import date as date_type
from datetime import datetime

from app.domain.entities.factor_model import FactorId, FactorStatus


@dataclass(frozen=True)
class FactorDefinitionOutput:
    """Output satu definisi factor (untuk GET /factors/available)."""

    factor_id: FactorId
    name: str
    description: str
    category: str


@dataclass(frozen=True)
class AnalyzeFactorModelInput:
    """
    Input untuk AnalyzeFactorModelUseCase.

    Dua cara menyediakan data return (bisa dikombinasikan):
    1. Kirim langsung `asset_returns`/`factor_returns` (array angka) --
       perilaku lama, tetap didukung penuh.
    2. Sediakan `asset_symbol` + `start_date` + `end_date` (+ opsional
       `benchmark_symbols`: pemetaan factor -> symbol proxy, mis.
       {FactorId.MARKET: "SPY"}) -- use case akan mencoba MENGAMBIL
       return series sungguhan lewat GetReturnSeriesUseCase (historical
       market data infra). Kalau resolusi ini gagal (mis. vendor
       historis belum tersedia), factor yang bersangkutan tetap jatuh
       ke status UNAVAILABLE seperti biasa -- TIDAK PERNAH dikarang.
    """

    user_id: uuid.UUID
    factor_ids: list[FactorId]
    asset_returns: list[float] | None = None
    factor_returns: dict[FactorId, list[float]] | None = None
    asset_symbol: str | None = None
    start_date: date_type | None = None
    end_date: date_type | None = None
    benchmark_symbols: dict[FactorId, str] | None = None


@dataclass(frozen=True)
class FactorExposureOutput:
    """Output hasil analisis satu factor."""

    factor_id: FactorId
    name: str
    status: FactorStatus
    exposure: float | None
    contribution: float | None
    reason: str | None


@dataclass(frozen=True)
class FactorModelResultOutput:
    """Output lengkap hasil analisis Generic Factor Model."""

    portfolio_value: float
    factors: list[FactorExposureOutput]
    total_factor_contribution: float
    explanation: str
    generated_at: datetime
