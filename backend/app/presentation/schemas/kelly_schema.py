"""
Presentation Schemas: Kelly Criterion Request & Response
"""

from datetime import date

from pydantic import BaseModel, Field, model_validator

from app.domain.value_objects.analysis_availability import AnalysisAvailability


class CalculateKellyRequestSchema(BaseModel):
    """Request body untuk POST /kelly/calculate."""

    mode: str = Field(..., pattern="^(binary|continuous)$")
    win_probability: float | None = Field(None, gt=0, lt=1)
    win_loss_ratio: float | None = Field(None, gt=0)
    expected_return: float | None = None
    variance: float | None = Field(None, gt=0)

    @model_validator(mode="after")
    def validate_mode_fields(self) -> "CalculateKellyRequestSchema":
        if self.mode == "binary":
            if self.win_probability is None or self.win_loss_ratio is None:
                raise ValueError("Mode 'binary' memerlukan win_probability dan win_loss_ratio")
        else:
            if self.expected_return is None or self.variance is None:
                raise ValueError("Mode 'continuous' memerlukan expected_return dan variance")
        return self


class CalculateKellyResponseSchema(BaseModel):
    """Response hasil kalkulasi Kelly."""

    kelly_fraction: float
    half_kelly_fraction: float
    expected_growth_rate: float


class CalculateKellyHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /kelly/historical -- HANYA mode continuous
    (lihat CalculateKellyFromHistoricalDataUseCase), tidak ada field
    `mode` karena mode binary tidak bisa diturunkan dari deret return.
    """

    symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date


class CalculateKellyHistoricalResponseSchema(BaseModel):
    """
    Response POST /kelly/historical. `expected_return`/`variance` adalah
    statistik riil (mean/variance return PER-PERIODE, tidak diannualisasi)
    yang diturunkan dari data historis -- lihat
    CalculateKellyFromHistoricalDataUseCase.
    """

    status: AnalysisAvailability
    result: CalculateKellyResponseSchema | None
    reason: str | None
    observations_used: int
    expected_return: float | None
    variance: float | None
