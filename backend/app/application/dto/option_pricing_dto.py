"""
Application DTOs untuk Option Pricing Use Case
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PriceOptionInput:
    """Input untuk PriceOptionUseCase."""

    spot_price: float
    strike_price: float
    time_to_expiry: float
    risk_free_rate: float
    volatility: float
    option_type: str


@dataclass(frozen=True)
class PriceOptionOutput:
    """Output berisi harga opsi beserta seluruh Greeks-nya."""

    price: float
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float
