"""
Domain Service: BlackScholesService
"""

import math
from dataclasses import dataclass

from scipy.stats import norm

from app.domain.value_objects.option_contract import OptionContract, OptionType


@dataclass(frozen=True)
class OptionGreeks:
    """Merepresentasikan seluruh Greeks standar untuk satu kontrak opsi."""

    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float


class BlackScholesService:
    """Domain service untuk pricing opsi Eropa dan perhitungan Greeks."""

    @staticmethod
    def _d1_d2(contract: OptionContract) -> tuple[float, float]:
        s = contract.spot_price
        k = contract.strike_price
        t = contract.time_to_expiry
        r = contract.risk_free_rate
        sigma = contract.volatility

        d1 = (math.log(s / k) + (r + 0.5 * sigma**2) * t) / (sigma * math.sqrt(t))
        d2 = d1 - sigma * math.sqrt(t)
        return d1, d2

    @classmethod
    def price(cls, contract: OptionContract) -> float:
        s = contract.spot_price
        k = contract.strike_price
        t = contract.time_to_expiry
        r = contract.risk_free_rate

        d1, d2 = cls._d1_d2(contract)

        if contract.option_type == OptionType.CALL:
            return s * norm.cdf(d1) - k * math.exp(-r * t) * norm.cdf(d2)
        return k * math.exp(-r * t) * norm.cdf(-d2) - s * norm.cdf(-d1)

    @classmethod
    def greeks(cls, contract: OptionContract) -> OptionGreeks:
        s = contract.spot_price
        k = contract.strike_price
        t = contract.time_to_expiry
        r = contract.risk_free_rate
        sigma = contract.volatility

        d1, d2 = cls._d1_d2(contract)
        pdf_d1 = norm.pdf(d1)

        gamma = pdf_d1 / (s * sigma * math.sqrt(t))
        vega = (s * pdf_d1 * math.sqrt(t)) / 100

        if contract.option_type == OptionType.CALL:
            delta = norm.cdf(d1)
            theta = (
                -(s * pdf_d1 * sigma) / (2 * math.sqrt(t))
                - r * k * math.exp(-r * t) * norm.cdf(d2)
            ) / 365
            rho = (k * t * math.exp(-r * t) * norm.cdf(d2)) / 100
        else:
            delta = norm.cdf(d1) - 1
            theta = (
                -(s * pdf_d1 * sigma) / (2 * math.sqrt(t))
                + r * k * math.exp(-r * t) * norm.cdf(-d2)
            ) / 365
            rho = (-k * t * math.exp(-r * t) * norm.cdf(-d2)) / 100

        return OptionGreeks(delta=delta, gamma=gamma, vega=vega, theta=theta, rho=rho)
