"""
Unit tests: RunEventDrivenBacktestUseCase (M24 Phase 1)

Covers two confirmed M23 findings and their fixes:

1. `_to_historical_price_bar()` used to hardcode `PriceInterval.DAILY`
   regardless of the actually requested timeframe -- fixed to thread
   the real requested interval through.
2. A bare crypto pair symbol (e.g. "BTCUSDT", missing the required
   "BINANCE:" exchange prefix) used to silently fall through
   `classify_symbol()` to MarketSegment.US_EQUITY and reach the equities
   provider (Massive) -- fixed with an explicit boundary-level
   rejection, BEFORE any historical-data fetch is attempted.

Uses FakeHistoricalMarketDataProvider (an in-memory test double
implementing the real provider interface) -- never touches the real
Binance/Massive API. This is a TEST FIXTURE, not production data.
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.application.dto.event_driven_backtest_dto import RunEventDrivenBacktestInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.run_event_driven_backtest import (
    InvalidBacktestRequestError,
    RunEventDrivenBacktestUseCase,
    _looks_like_unprefixed_crypto_pair,
    _to_historical_price_bar,
)
from app.domain.entities.historical_price_bar import PriceInterval
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository


def _bars(symbol: str, n: int, interval: PriceInterval = PriceInterval.DAILY, seed: int = 5):
    from app.domain.entities.historical_price_bar import HistoricalPriceBar

    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.0), 1.0))
    return [
        HistoricalPriceBar(
            symbol=symbol,
            date=date(2026, 1, 1) + timedelta(days=i),
            interval=interval,
            open=Decimal(str(p)),
            high=Decimal(str(p)),
            low=Decimal(str(p)),
            close=Decimal(str(p)),
            adjusted_close=Decimal(str(p)),
            volume=1000,
        )
        for i, p in enumerate(prices)
    ]


def _base_input(**overrides) -> RunEventDrivenBacktestInput:
    defaults = dict(
        symbol="BINANCE:BTCUSDT",
        timeframe="1D",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 6, 1),
        initial_capital=Decimal("10000"),
        strategy="sma_crossover",
        strategy_parameters={"fast_period": 5, "slow_period": 15},
        commission=Decimal("0.001"),
        slippage=Decimal("0.0005"),
        position_sizing_method="fixed_fraction",
        position_size=Decimal("0.5"),
    )
    defaults.update(overrides)
    return RunEventDrivenBacktestInput(**defaults)


def _use_case(provider: FakeHistoricalMarketDataProvider) -> RunEventDrivenBacktestUseCase:
    return RunEventDrivenBacktestUseCase(
        GetHistoricalMarketDataUseCase(FakeHistoricalPriceRepository(), provider)
    )


# --- Fix 1: interval threading (not hardcoded PriceInterval.DAILY) ---


class TestToHistoricalPriceBarIntervalThreading:
    def test_daily_request_produces_daily_interval(self):
        from app.application.dto.historical_market_data_dto import HistoricalPriceBarOutput

        bar = HistoricalPriceBarOutput(
            date=date(2026, 1, 1),
            open=100.0,
            high=101.0,
            low=99.0,
            close=100.5,
            adjusted_close=100.5,
            volume=1000,
        )
        result = _to_historical_price_bar("BINANCE:BTCUSDT", bar, PriceInterval.DAILY)
        assert result.interval is PriceInterval.DAILY

    def test_non_daily_timeframe_produces_the_matching_interval_not_daily(self):
        from app.application.dto.historical_market_data_dto import HistoricalPriceBarOutput

        bar = HistoricalPriceBarOutput(
            date=date(2026, 1, 1),
            open=100.0,
            high=101.0,
            low=99.0,
            close=100.5,
            adjusted_close=100.5,
            volume=1000,
        )
        result = _to_historical_price_bar("BINANCE:BTCUSDT", bar, PriceInterval.ONE_HOUR)
        assert result.interval is PriceInterval.ONE_HOUR
        assert result.interval is not PriceInterval.DAILY

    def test_interval_is_not_always_daily_across_all_seven_timeframes(self):
        from app.application.dto.historical_market_data_dto import HistoricalPriceBarOutput

        bar = HistoricalPriceBarOutput(
            date=date(2026, 1, 1), open=1.0, high=1.0, low=1.0, close=1.0, adjusted_close=1.0, volume=1
        )
        produced_intervals = {
            _to_historical_price_bar("X", bar, interval).interval
            for interval in PriceInterval
        }
        # All 7 PriceInterval members must be reachable -- proves the
        # function is not silently collapsing everything to DAILY.
        assert produced_intervals == set(PriceInterval)

    def test_ohlcv_values_are_preserved_exactly_regardless_of_interval(self):
        from app.application.dto.historical_market_data_dto import HistoricalPriceBarOutput

        bar = HistoricalPriceBarOutput(
            date=date(2026, 3, 15),
            open=12345.6789,
            high=12399.99,
            low=12300.01,
            close=12350.5,
            adjusted_close=None,
            volume=987654,
        )
        result = _to_historical_price_bar("BINANCE:BTCUSDT", bar, PriceInterval.FIFTEEN_MINUTE)

        assert result.open == Decimal(str(12345.6789))
        assert result.high == Decimal(str(12399.99))
        assert result.low == Decimal(str(12300.01))
        assert result.close == Decimal(str(12350.5))
        assert result.adjusted_close is None
        assert result.volume == 987654
        assert result.date == date(2026, 3, 15)
        assert result.symbol == "BINANCE:BTCUSDT"


class TestExecuteThreadsRequestedTimeframeIntoCandles:
    @pytest.mark.asyncio
    async def test_execute_with_1h_timeframe_does_not_crash_and_resolves(self):
        """End-to-end (through the use case, fake provider): a non-daily
        timeframe request completes successfully -- the interval fix
        does not break the resolution/execution flow."""
        provider = FakeHistoricalMarketDataProvider()
        provider.set_bars("BINANCE:BTCUSDT", _bars("BINANCE:BTCUSDT", 100, interval=PriceInterval.ONE_HOUR))
        use_case = _use_case(provider)

        output = await use_case.execute(_base_input(timeframe="1h"))

        assert output.status == AnalysisAvailability.AVAILABLE


# --- Fix 2: bare crypto-pair symbol rejected at the request boundary ---


class TestSymbolValidationBoundary:
    def test_looks_like_unprefixed_crypto_pair_detects_bare_btcusdt(self):
        assert _looks_like_unprefixed_crypto_pair("BTCUSDT") is True
        assert _looks_like_unprefixed_crypto_pair("btcusdt") is True  # case-insensitive
        assert _looks_like_unprefixed_crypto_pair(" BTCUSDT ") is True  # whitespace-tolerant

    def test_looks_like_unprefixed_crypto_pair_false_for_properly_prefixed_symbols(self):
        assert _looks_like_unprefixed_crypto_pair("BINANCE:BTCUSDT") is False
        assert _looks_like_unprefixed_crypto_pair("IDX:BBCA") is False

    def test_looks_like_unprefixed_crypto_pair_false_for_ordinary_equity_tickers(self):
        assert _looks_like_unprefixed_crypto_pair("AAPL") is False
        assert _looks_like_unprefixed_crypto_pair("MSFT") is False
        assert _looks_like_unprefixed_crypto_pair("GOOGL") is False

    @pytest.mark.asyncio
    async def test_bare_btcusdt_is_rejected_before_any_historical_fetch(self):
        provider = FakeHistoricalMarketDataProvider()
        use_case = _use_case(provider)

        with pytest.raises(InvalidBacktestRequestError) as exc_info:
            await use_case.execute(_base_input(symbol="BTCUSDT"))

        assert "BINANCE:BTCUSDT" in str(exc_info.value)
        # The historical provider must NEVER have been called -- the
        # symbol never reached classify_symbol()/provider routing at all.
        assert provider.call_count == 0

    @pytest.mark.asyncio
    async def test_binance_prefixed_btcusdt_is_accepted_and_reaches_the_provider(self):
        provider = FakeHistoricalMarketDataProvider()
        provider.set_bars("BINANCE:BTCUSDT", _bars("BINANCE:BTCUSDT", 100))
        use_case = _use_case(provider)

        output = await use_case.execute(_base_input(symbol="BINANCE:BTCUSDT"))

        assert output.status == AnalysisAvailability.AVAILABLE
        assert provider.call_count >= 1

    @pytest.mark.asyncio
    async def test_ordinary_equity_symbol_is_unaffected_by_the_new_validation(self):
        provider = FakeHistoricalMarketDataProvider()
        provider.set_bars("AAPL", _bars("AAPL", 100))
        use_case = _use_case(provider)

        output = await use_case.execute(_base_input(symbol="AAPL"))

        assert output.status == AnalysisAvailability.AVAILABLE

    @pytest.mark.asyncio
    async def test_bare_crypto_pair_other_than_btc_is_also_rejected(self):
        """The fix is symbol-agnostic (suffix-based), not a BTC-specific
        special case -- proves no new hardcoded symbol alias was added."""
        provider = FakeHistoricalMarketDataProvider()
        use_case = _use_case(provider)

        with pytest.raises(InvalidBacktestRequestError):
            await use_case.execute(_base_input(symbol="ETHUSDT"))
        assert provider.call_count == 0
