"""
Presentation Schemas: Option Pricing Request & Response
"""

from pydantic import BaseModel, Field


class PriceOptionRequestSchema(BaseModel):
    """Request body untuk POST /quant/options/price."""

    spot_price: float = Field(..., gt=0, description="Harga aset underlying saat ini")
    strike_price: float = Field(..., gt=0, description="Harga strike (exercise) opsi")
    time_to_expiry: float = Field(..., gt=0, description="Waktu jatuh tempo dalam tahun (misal 0.5 = 6 bulan)")
    risk_free_rate: float = Field(..., description="Suku bunga bebas risiko tahunan (misal 0.05 = 5%)")
    volatility: float = Field(..., gt=0, description="Volatilitas tahunan (misal 0.2 = 20%)")
    option_type: str = Field(..., pattern="^(call|put)$", description="Jenis opsi: 'call' atau 'put'")


class PriceOptionResponseSchema(BaseModel):
    """Response berisi harga opsi dan seluruh Greeks."""

    price: float
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float
