"""
Unit Tests: HistoricalPriceValidationService
"""

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.exceptions.domain_exceptions import InvalidPriceBarError
from app.domain.services.historical_price_validation_service import (
    HistoricalPriceValidationService,
)


def _bar(
    day: int,
    open_=Decimal("100"),
    high=Decimal("105"),
    low=Decimal("95"),
    close=Decimal("102"),
    adjusted_close=Decimal("102"),
    volume=1000,
    symbol="AAPL",
) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=date(2026, 1, day),
        interval=PriceInterval.DAILY,
        open=open_,
        high=high,
        low=low,
        close=close,
        adjusted_close=adjusted_close,
        volume=volume,
    )


def _intraday_bar(hour: int, minute: int, symbol: str = "AAPL") -> HistoricalPriceBar:
    ts = datetime(2026, 1, 1, hour, minute, tzinfo=timezone.utc)
    return HistoricalPriceBar(
        symbol=symbol,
        date=ts.date(),
        interval=PriceInterval.ONE_MINUTE,
        open=Decimal("100"),
        high=Decimal("105"),
        low=Decimal("95"),
        close=Decimal("102"),
        adjusted_close=None,
        volume=1000,
        timestamp=ts,
    )


class TestIntradayBarsWithSameDateAreNotFalseDuplicates:
    """
    Regression: multiple intraday bars sharing the same `date` (mis. dua
    bar 1-menit di hari yang sama) HARUS lolos -- hanya `timestamp`
    identik yang berarti duplikat sungguhan.
    """

    def test_multiple_bars_same_date_different_timestamp_are_accepted(self):
        bars = [_intraday_bar(9, 30), _intraday_bar(9, 31), _intraday_bar(9, 32)]

        result = HistoricalPriceValidationService.validate_and_sort(bars)

        assert len(result) == 3
        assert [b.timestamp for b in result] == [
            bars[0].timestamp,
            bars[1].timestamp,
            bars[2].timestamp,
        ]

    def test_identical_timestamp_is_still_rejected_as_duplicate(self):
        bars = [_intraday_bar(9, 30), _intraday_bar(9, 30)]

        with pytest.raises(InvalidPriceBarError):
            HistoricalPriceValidationService.validate_and_sort(bars)


class TestValidBars:
    def test_valid_bars_pass_unchanged(self):
        bars = [_bar(1), _bar(2)]

        result = HistoricalPriceValidationService.validate_and_sort(bars)

        assert len(result) == 2

    def test_empty_list_is_valid(self):
        result = HistoricalPriceValidationService.validate_and_sort([])

        assert result == []

    def test_bar_without_adjusted_close_is_valid(self):
        bars = [_bar(1, adjusted_close=None)]

        result = HistoricalPriceValidationService.validate_and_sort(bars)

        assert result[0].adjusted_close is None


class TestSorting:
    def test_unsorted_input_is_sorted_ascending(self):
        bars = [_bar(3), _bar(1), _bar(2)]

        result = HistoricalPriceValidationService.validate_and_sort(bars)

        assert [b.date.day for b in result] == [1, 2, 3]


class TestDuplicateDetection:
    def test_duplicate_dates_are_rejected(self):
        bars = [_bar(1), _bar(1)]

        with pytest.raises(InvalidPriceBarError):
            HistoricalPriceValidationService.validate_and_sort(bars)


class TestInvalidPrices:
    def test_negative_open_is_rejected(self):
        bars = [_bar(1, open_=Decimal("-10"))]

        with pytest.raises(InvalidPriceBarError):
            HistoricalPriceValidationService.validate_and_sort(bars)

    def test_zero_close_is_rejected(self):
        bars = [_bar(1, close=Decimal("0"))]

        with pytest.raises(InvalidPriceBarError):
            HistoricalPriceValidationService.validate_and_sort(bars)

    def test_nan_price_is_rejected(self):
        bars = [_bar(1, close=Decimal("NaN"))]

        with pytest.raises(InvalidPriceBarError):
            HistoricalPriceValidationService.validate_and_sort(bars)

    def test_infinite_price_is_rejected(self):
        bars = [_bar(1, high=Decimal("Infinity"))]

        with pytest.raises(InvalidPriceBarError):
            HistoricalPriceValidationService.validate_and_sort(bars)

    def test_negative_adjusted_close_is_rejected(self):
        bars = [_bar(1, adjusted_close=Decimal("-1"))]

        with pytest.raises(InvalidPriceBarError):
            HistoricalPriceValidationService.validate_and_sort(bars)


class TestInvalidOHLCRelationships:
    def test_high_less_than_low_is_rejected(self):
        bars = [_bar(1, high=Decimal("90"), low=Decimal("95"))]

        with pytest.raises(InvalidPriceBarError):
            HistoricalPriceValidationService.validate_and_sort(bars)

    def test_high_less_than_close_is_rejected(self):
        bars = [_bar(1, high=Decimal("100"), close=Decimal("110"))]

        with pytest.raises(InvalidPriceBarError):
            HistoricalPriceValidationService.validate_and_sort(bars)

    def test_low_greater_than_open_is_rejected(self):
        bars = [_bar(1, low=Decimal("99"), open_=Decimal("95"))]

        with pytest.raises(InvalidPriceBarError):
            HistoricalPriceValidationService.validate_and_sort(bars)


class TestVolume:
    def test_negative_volume_is_rejected(self):
        bars = [_bar(1, volume=-100)]

        with pytest.raises(InvalidPriceBarError):
            HistoricalPriceValidationService.validate_and_sort(bars)

    def test_zero_volume_is_allowed(self):
        bars = [_bar(1, volume=0)]

        result = HistoricalPriceValidationService.validate_and_sort(bars)

        assert result[0].volume == 0
