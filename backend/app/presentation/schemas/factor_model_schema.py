"""
Presentation Schemas: Generic Factor Model Request & Response

Whitelist ketat via Pydantic enum (FactorId) -- factor id yang tidak
dikenal langsung ditolak FastAPI dengan 422 sebelum menyentuh domain
layer. Validator eksplisit menolak NaN/Infinity dan payload yang
terlalu besar (lihat brief task bagian Security).
"""

import math
from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.domain.entities.factor_model import FactorId, FactorStatus

_MAX_RETURN_SERIES_LENGTH = 100_000


def _reject_non_finite(values: list[float], field_name: str) -> list[float]:
    for v in values:
        if not math.isfinite(v):
            raise ValueError(f"{field_name} must not contain NaN or Infinity")
    return values


class FactorDefinitionResponseSchema(BaseModel):
    """Response satu definisi factor."""

    factor_id: FactorId
    name: str
    description: str
    category: str


class AnalyzeFactorModelRequestSchema(BaseModel):
    """
    Request body untuk POST /factors/analyze.

    `asset_symbol`/`start_date`/`end_date`/`benchmark_symbols` opsional
    -- kalau diisi (dan asset_returns/factor_returns tidak diisi
    langsung), backend akan mencoba meresolusi return series lewat
    historical market data infra alih-alih meminta client menghitung
    sendiri. Lihat docstring AnalyzeFactorModelInput.
    """

    factor_ids: list[FactorId] = Field(..., min_length=1, max_length=len(FactorId))
    asset_returns: list[float] | None = Field(None, max_length=_MAX_RETURN_SERIES_LENGTH)
    factor_returns: dict[FactorId, list[float]] | None = None
    asset_symbol: str | None = Field(None, max_length=20)
    start_date: date | None = None
    end_date: date | None = None
    benchmark_symbols: dict[FactorId, str] | None = None

    @field_validator("asset_returns")
    @classmethod
    def _validate_asset_returns(cls, value: list[float] | None) -> list[float] | None:
        if value is None:
            return value
        return _reject_non_finite(value, "asset_returns")

    @field_validator("factor_returns")
    @classmethod
    def _validate_factor_returns(
        cls, value: dict[FactorId, list[float]] | None
    ) -> dict[FactorId, list[float]] | None:
        if value is None:
            return value
        for factor_id, returns in value.items():
            if len(returns) > _MAX_RETURN_SERIES_LENGTH:
                raise ValueError(f"factor_returns[{factor_id}] exceeds maximum length")
            _reject_non_finite(returns, f"factor_returns[{factor_id}]")
        return value


class FactorExposureResponseSchema(BaseModel):
    """Response hasil analisis satu factor."""

    factor_id: FactorId
    name: str
    status: FactorStatus
    exposure: float | None
    contribution: float | None
    reason: str | None


class FactorModelResultResponseSchema(BaseModel):
    """Response POST /factors/analyze."""

    portfolio_value: float
    factors: list[FactorExposureResponseSchema]
    total_factor_contribution: float
    explanation: str
    generated_at: datetime
