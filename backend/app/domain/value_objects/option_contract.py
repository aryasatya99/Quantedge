"""
Value Object: OptionContract
"""

from dataclasses import dataclass
from enum import Enum

from app.domain.exceptions.domain_exceptions import InvalidOptionParametersError


class OptionType(str, Enum):
    """Jenis opsi: Call (hak beli) atau Put (hak jual)."""

    CALL = "call"
    PUT = "put"


@dataclass(frozen=True)
class OptionContract:
    """Parameter kontrak opsi Eropa untuk pricing Black-Scholes."""

    spot_price: float
    strike_price: float
    time_to_expiry: float
    risk_free_rate: float
    volatility: float
    option_type: OptionType

    def __post_init__(self) -> None:
        if self.spot_price <= 0:
            raise InvalidOptionParametersError("Spot price harus lebih besar dari nol")
        if self.strike_price <= 0:
            raise InvalidOptionParametersError("Strike price harus lebih besar dari nol")
        if self.time_to_expiry <= 0:
            raise InvalidOptionParametersError("Time to expiry harus lebih besar dari nol")
        if self.volatility <= 0:
            raise InvalidOptionParametersError("Volatility harus lebih besar dari nol")
