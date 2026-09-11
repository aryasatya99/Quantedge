"""
Unit Tests: BlackScholesService

Menguji korektnnya rumus Black-Scholes terhadap nilai referensi standar
industri (Hull, "Options, Futures, and Other Derivatives"), dan
memverifikasi properti matematis fundamental seperti Put-Call Parity.
"""

import math

import pytest

from app.domain.services.black_scholes_service import BlackScholesService
from app.domain.value_objects.option_contract import OptionContract, OptionType


@pytest.fixture
def standard_call_contract() -> OptionContract:
    """Kontrak referensi standar: S=100, K=100, T=1, r=5%, sigma=20%."""
    return OptionContract(
        spot_price=100,
        strike_price=100,
        time_to_expiry=1,
        risk_free_rate=0.05,
        volatility=0.2,
        option_type=OptionType.CALL,
    )


@pytest.fixture
def standard_put_contract() -> OptionContract:
    """Kontrak put dengan parameter sama seperti standard_call_contract."""
    return OptionContract(
        spot_price=100,
        strike_price=100,
        time_to_expiry=1,
        risk_free_rate=0.05,
        volatility=0.2,
        option_type=OptionType.PUT,
    )


class TestBlackScholesPrice:
    """Test suite untuk BlackScholesService.price()."""

    def test_call_price_matches_reference_value(self, standard_call_contract):
        price = BlackScholesService.price(standard_call_contract)
        assert price == pytest.approx(10.4506, abs=1e-4)

    def test_put_price_matches_reference_value(self, standard_put_contract):
        price = BlackScholesService.price(standard_put_contract)
        assert price == pytest.approx(5.5735, abs=1e-4)

    def test_put_call_parity_holds(self, standard_call_contract, standard_put_contract):
        """
        Put-Call Parity: C - P = S - K*e^(-rT). Ini properti matematis
        fundamental yang HARUS selalu benar untuk model pricing yang benar.
        """
        call_price = BlackScholesService.price(standard_call_contract)
        put_price = BlackScholesService.price(standard_put_contract)

        left_side = call_price - put_price
        right_side = 100 - 100 * math.exp(-0.05 * 1)

        assert left_side == pytest.approx(right_side, abs=1e-6)

    def test_deep_in_the_money_call_approaches_intrinsic_value(self):
        """Call yang sangat dalam ITM harganya harus mendekati nilai intrinsik (S-K)."""
        contract = OptionContract(
            spot_price=200, strike_price=100, time_to_expiry=0.01,
            risk_free_rate=0.05, volatility=0.2, option_type=OptionType.CALL,
        )
        price = BlackScholesService.price(contract)
        intrinsic_value = 200 - 100
        assert price == pytest.approx(intrinsic_value, abs=1.0)

    def test_call_price_increases_with_volatility(self):
        """Harga opsi (call maupun put) harus naik seiring naiknya volatility."""
        low_vol = OptionContract(
            spot_price=100, strike_price=100, time_to_expiry=1,
            risk_free_rate=0.05, volatility=0.1, option_type=OptionType.CALL,
        )
        high_vol = OptionContract(
            spot_price=100, strike_price=100, time_to_expiry=1,
            risk_free_rate=0.05, volatility=0.4, option_type=OptionType.CALL,
        )
        assert BlackScholesService.price(high_vol) > BlackScholesService.price(low_vol)


class TestBlackScholesGreeks:
    """Test suite untuk BlackScholesService.greeks()."""

    def test_call_delta_matches_reference_value(self, standard_call_contract):
        greeks = BlackScholesService.greeks(standard_call_contract)
        assert greeks.delta == pytest.approx(0.6368, abs=1e-4)

    def test_call_delta_between_zero_and_one(self, standard_call_contract):
        """Delta call HARUS selalu berada di rentang [0, 1]."""
        greeks = BlackScholesService.greeks(standard_call_contract)
        assert 0 <= greeks.delta <= 1

    def test_put_delta_between_negative_one_and_zero(self, standard_put_contract):
        """Delta put HARUS selalu berada di rentang [-1, 0]."""
        greeks = BlackScholesService.greeks(standard_put_contract)
        assert -1 <= greeks.delta <= 0

    def test_gamma_is_same_for_call_and_put(self, standard_call_contract, standard_put_contract):
        """Gamma adalah properti matematis yang SAMA untuk call dan put dengan parameter identik."""
        call_greeks = BlackScholesService.greeks(standard_call_contract)
        put_greeks = BlackScholesService.greeks(standard_put_contract)
        assert call_greeks.gamma == pytest.approx(put_greeks.gamma, abs=1e-10)

    def test_vega_is_same_for_call_and_put(self, standard_call_contract, standard_put_contract):
        """Vega juga merupakan properti matematis yang sama untuk call dan put."""
        call_greeks = BlackScholesService.greeks(standard_call_contract)
        put_greeks = BlackScholesService.greeks(standard_put_contract)
        assert call_greeks.vega == pytest.approx(put_greeks.vega, abs=1e-10)

    def test_gamma_is_always_positive(self, standard_call_contract):
        """Gamma HARUS selalu positif (baik untuk call maupun put)."""
        greeks = BlackScholesService.greeks(standard_call_contract)
        assert greeks.gamma > 0


class TestOptionContractValidation:
    """Test suite untuk validasi input OptionContract."""

    def test_negative_spot_price_raises_error(self):
        from app.domain.exceptions.domain_exceptions import InvalidOptionParametersError

        with pytest.raises(InvalidOptionParametersError):
            OptionContract(
                spot_price=-100, strike_price=100, time_to_expiry=1,
                risk_free_rate=0.05, volatility=0.2, option_type=OptionType.CALL,
            )

    def test_zero_volatility_raises_error(self):
        from app.domain.exceptions.domain_exceptions import InvalidOptionParametersError

        with pytest.raises(InvalidOptionParametersError):
            OptionContract(
                spot_price=100, strike_price=100, time_to_expiry=1,
                risk_free_rate=0.05, volatility=0, option_type=OptionType.CALL,
            )
