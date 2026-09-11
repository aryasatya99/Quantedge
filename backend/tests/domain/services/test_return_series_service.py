"""
Unit Tests: ReturnSeriesService
"""

from datetime import date
from decimal import Decimal

import pytest

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.exceptions.domain_exceptions import InvalidPriceSeriesError
from app.domain.services.return_series_service import PriceField, ReturnSeriesService, ReturnType


def _bar(day: int, close: str, adjusted_close: str | None = None) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol="AAPL",
        date=date(2026, 1, day),
        interval=PriceInterval.DAILY,
        open=Decimal(close),
        high=Decimal(close),
        low=Decimal(close),
        close=Decimal(close),
        adjusted_close=Decimal(adjusted_close) if adjusted_close is not None else None,
        volume=1000,
    )


class TestSimpleReturns:
    def test_computes_correct_simple_returns(self):
        result = ReturnSeriesService.simple_returns([100.0, 110.0, 99.0])

        assert result[0] == pytest.approx(0.10)
        assert result[1] == pytest.approx(-0.10)

    def test_output_length_is_one_less_than_input(self):
        result = ReturnSeriesService.simple_returns([100.0, 105.0, 110.0, 108.0])

        assert len(result) == 3

    def test_too_few_prices_raises_error(self):
        with pytest.raises(InvalidPriceSeriesError):
            ReturnSeriesService.simple_returns([100.0])


class TestLogReturns:
    def test_computes_correct_log_returns(self):
        import math

        result = ReturnSeriesService.log_returns([100.0, 110.0])

        assert result[0] == pytest.approx(math.log(1.1))

    def test_rejects_zero_price(self):
        with pytest.raises(InvalidPriceSeriesError):
            ReturnSeriesService.log_returns([100.0, 0.0])

    def test_rejects_negative_price(self):
        with pytest.raises(InvalidPriceSeriesError):
            ReturnSeriesService.log_returns([100.0, -5.0])


class TestFromBars:
    def test_computes_returns_from_close_by_default(self):
        bars = [_bar(1, "100"), _bar(2, "110")]

        result = ReturnSeriesService.from_bars(bars, ReturnType.SIMPLE)

        assert result[0] == pytest.approx(0.10)

    def test_computes_returns_from_adjusted_close_when_requested(self):
        bars = [_bar(1, "100", adjusted_close="90"), _bar(2, "110", adjusted_close="99")]

        result = ReturnSeriesService.from_bars(bars, ReturnType.SIMPLE, PriceField.ADJUSTED_CLOSE)

        assert result[0] == pytest.approx(0.10)

    def test_does_not_silently_substitute_close_for_missing_adjusted_close(self):
        bars = [_bar(1, "100", adjusted_close=None), _bar(2, "110", adjusted_close="99")]

        with pytest.raises(InvalidPriceSeriesError):
            ReturnSeriesService.from_bars(bars, ReturnType.SIMPLE, PriceField.ADJUSTED_CLOSE)

    def test_log_return_type_uses_log_calculation(self):
        import math

        bars = [_bar(1, "100"), _bar(2, "110")]

        result = ReturnSeriesService.from_bars(bars, ReturnType.LOG)

        assert result[0] == pytest.approx(math.log(1.1))


class TestMissingObservationsNotFabricated:
    def test_missing_dates_are_not_treated_as_zero_return(self):
        """Deret dengan gap tanggal tidak boleh menghasilkan return 0 palsu di titik yang hilang."""
        bars = [_bar(1, "100"), _bar(5, "121")]  # gap dari tanggal 2-4, tidak ada bar

        result = ReturnSeriesService.from_bars(bars, ReturnType.SIMPLE)

        # Hanya SATU return dihitung (antara bar yang benar-benar ada),
        # bukan 4 return dengan nilai nol yang dikarang untuk tanggal kosong.
        assert len(result) == 1
        assert result[0] == pytest.approx(0.21)
