"""
Use Case: PriceOptionUseCase

Mengorkestrasi alur pricing opsi: menerima input mentah, membungkusnya
jadi OptionContract (dengan validasi), memanggil BlackScholesService
untuk pricing dan Greeks, lalu mengembalikan hasil gabungan sebagai DTO.

Use case ini SANGAT tipis karena seluruh business logic (rumus
matematis) sudah ada di BlackScholesService (domain service) --
use case di sini murni orkestrasi, sesuai prinsip Clean Architecture.
"""

from app.application.dto.option_pricing_dto import PriceOptionInput, PriceOptionOutput
from app.domain.services.black_scholes_service import BlackScholesService
from app.domain.value_objects.option_contract import OptionContract, OptionType


class PriceOptionUseCase:
    """Use case untuk menghitung harga opsi dan Greeks-nya."""

    def execute(self, input_data: PriceOptionInput) -> PriceOptionOutput:
        """Menjalankan alur pricing opsi, mengembalikan harga dan Greeks."""
        contract = OptionContract(
            spot_price=input_data.spot_price,
            strike_price=input_data.strike_price,
            time_to_expiry=input_data.time_to_expiry,
            risk_free_rate=input_data.risk_free_rate,
            volatility=input_data.volatility,
            option_type=OptionType(input_data.option_type),
        )

        price = BlackScholesService.price(contract)
        greeks = BlackScholesService.greeks(contract)

        return PriceOptionOutput(
            price=price,
            delta=greeks.delta,
            gamma=greeks.gamma,
            vega=greeks.vega,
            theta=greeks.theta,
            rho=greeks.rho,
        )
