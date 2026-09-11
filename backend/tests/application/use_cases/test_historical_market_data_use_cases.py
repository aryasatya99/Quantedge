"""
Unit Tests: GetHistoricalMarketDataUseCase / GetReturnSeriesUseCase
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.application.dto.historical_market_data_dto import (
    GetHistoricalPricesInput,
    GetReturnSeriesInput,
)
from app.application.use_cases.get_historical_market_data import (
    MAX_RANGE_DAYS,
    GetHistoricalMarketDataUseCase,
)
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.exceptions.domain_exceptions import (
    HistoricalDataProviderUnavailableError,
    InvalidHistoricalRangeError,
    InvalidPriceBarError,
    InvalidPriceSeriesError,
    InvalidSymbolError,
)
from app.domain.services.return_series_service import PriceField, ReturnType
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository


def _bar(day: int, close: str, symbol: str = "AAPL") -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=date(2026, 1, day),
        interval=PriceInterval.DAILY,
        open=Decimal(close),
        high=Decimal(close),
        low=Decimal(close),
        close=Decimal(close),
        adjusted_close=Decimal(close),
        volume=1000,
    )


@pytest.fixture
def repository() -> FakeHistoricalPriceRepository:
    return FakeHistoricalPriceRepository()


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def use_case(repository, provider) -> GetHistoricalMarketDataUseCase:
    return GetHistoricalMarketDataUseCase(repository, provider)


class TestIdxSymbolsAreExplicitlyUnsupported:
    """
    IDX (Indonesian equities) has no real provider configured -- the use
    case MUST reject it with an honest UnsupportedMarketError, never
    silently serve stale/other data or fabricate bars.
    """

    async def test_idx_symbol_raises_unsupported_market_error(self, use_case, provider, repository):
        from app.domain.exceptions.domain_exceptions import UnsupportedMarketError

        with pytest.raises(UnsupportedMarketError):
            await use_case.execute(
                GetHistoricalPricesInput(
                    symbol="IDX:BBCA",
                    start_date=date(2026, 1, 1),
                    end_date=date(2026, 1, 7),
                    interval="DAILY",
                )
            )

        assert provider.call_count == 0
        assert repository.upsert_call_count == 0


class TestIntradayIntervalsBypassPersistentCache:
    """
    Intraday intervals are never cached to PostgreSQL (see PriceInterval
    docstring: the (symbol, date, interval) unique constraint can't
    distinguish multiple bars on the same day) -- every request must
    fetch fresh from the provider, and never be written to the repo.
    """

    async def test_intraday_request_always_calls_provider_and_never_persists(
        self, use_case, provider, repository
    ):
        provider.set_bars(
            "AAPL",
            [
                HistoricalPriceBar(
                    symbol="AAPL",
                    date=date(2026, 1, 1),
                    interval=PriceInterval.ONE_MINUTE,
                    open=Decimal("100"),
                    high=Decimal("101"),
                    low=Decimal("99"),
                    close=Decimal("100.5"),
                    adjusted_close=None,
                    volume=10,
                )
            ],
        )

        result = await use_case.execute(
            GetHistoricalPricesInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 1),
                interval="ONE_MINUTE",
            )
        )

        assert len(result.bars) == 1
        assert provider.call_count == 1
        assert repository.upsert_call_count == 0

        # Second identical request still hits the provider again (no cache).
        await use_case.execute(
            GetHistoricalPricesInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 1),
                interval="ONE_MINUTE",
            )
        )
        assert provider.call_count == 2


class TestCryptoAlwaysBypassesPersistentCacheRegardlessOfInterval:
    """
    Root cause of the BTC live-vs-historical price audit: crypto DAILY
    bars used to go through the same PostgreSQL cache-aside path as
    equities. If a symbol was ever cached BEFORE the historical-provider
    routing fix (crypto -> Binance, equities -> Massive), a stale
    Massive-sourced row could keep being served even after routing was
    corrected -- silently reintroducing venue-mixing. Crypto must always
    fetch fresh and never read/write the cache, for EVERY interval
    (not just intraday), so the provider actually serving the data is
    always the one currently wired up.
    """

    async def test_crypto_daily_never_reads_the_cache_even_if_a_row_already_exists(
        self, use_case, provider, repository
    ):
        # Simulate a stale row already cached (as if written by a
        # previous, differently-routed provider).
        await repository.upsert_bars(
            [
                HistoricalPriceBar(
                    symbol="BINANCE:BTCUSDT",
                    date=date(2026, 1, 1),
                    interval=PriceInterval.DAILY,
                    open=Decimal("1"),
                    high=Decimal("1"),
                    low=Decimal("1"),
                    close=Decimal("1"),
                    adjusted_close=None,
                    volume=1,
                )
            ]
        )
        provider.set_bars(
            "BINANCE:BTCUSDT",
            [
                HistoricalPriceBar(
                    symbol="BINANCE:BTCUSDT",
                    date=date(2026, 1, 1),
                    interval=PriceInterval.DAILY,
                    open=Decimal("64200"),
                    high=Decimal("64500"),
                    low=Decimal("64000"),
                    close=Decimal("64210.32"),
                    adjusted_close=None,
                    volume=100,
                )
            ],
        )

        result = await use_case.execute(
            GetHistoricalPricesInput(
                symbol="BINANCE:BTCUSDT",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 1),
                interval="DAILY",
            )
        )

        assert provider.call_count == 1  # fetched fresh, ignored the stale cached row
        assert float(result.bars[0].close) == 64210.32

    async def test_crypto_daily_never_persists_to_the_cache(self, use_case, provider, repository):
        provider.set_bars(
            "BINANCE:BTCUSDT",
            [
                HistoricalPriceBar(
                    symbol="BINANCE:BTCUSDT",
                    date=date(2026, 1, 1),
                    interval=PriceInterval.DAILY,
                    open=Decimal("64200"),
                    high=Decimal("64500"),
                    low=Decimal("64000"),
                    close=Decimal("64210.32"),
                    adjusted_close=None,
                    volume=100,
                )
            ],
        )

        await use_case.execute(
            GetHistoricalPricesInput(
                symbol="BINANCE:BTCUSDT",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 1),
                interval="DAILY",
            )
        )

        assert repository.upsert_call_count == 0

    async def test_equity_daily_still_uses_the_cache_as_before(self, use_case, provider, repository):
        provider.set_bars(
            "AAPL",
            [
                HistoricalPriceBar(
                    symbol="AAPL",
                    date=date(2026, 1, 1),
                    interval=PriceInterval.DAILY,
                    open=Decimal("100"),
                    high=Decimal("101"),
                    low=Decimal("99"),
                    close=Decimal("100.5"),
                    adjusted_close=None,
                    volume=10,
                )
            ],
        )

        await use_case.execute(
            GetHistoricalPricesInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 1),
                interval="DAILY",
            )
        )
        assert provider.call_count == 1
        assert repository.upsert_call_count == 1  # equities still persist, unaffected by the fix

        # Second identical request now reads from cache, no second provider call.
        await use_case.execute(
            GetHistoricalPricesInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 1),
                interval="DAILY",
            )
        )
        assert provider.call_count == 1


class TestIntradayEmptyResultWidensSearchWindow:
    """
    Root cause of "1m/5m chart blank for AAPL/SPXX but fine for BTCUSD":
    a short intraday lookback (e.g. 1m's ~30h window from the Flutter
    client) can land ENTIRELY on non-trading days for an equity/index
    symbol (weekend, or Monday before market open) -- the vendor
    genuinely has zero bars for that exact range, which is NOT a
    symbol-mapping/interval-support/parsing bug (proved elsewhere: the
    same provider code path handles every interval and every US equity
    symbol identically; crypto never hits this because it trades 24/7).
    The use case must retry ONCE with the start date pushed back
    `_INTRADAY_EMPTY_RESULT_WIDEN_DAYS` days before giving up with an
    empty list, so a request that happens to land on a weekend/holiday
    still surfaces the most recent available trading session instead of
    a permanently blank chart.
    """

    async def test_empty_first_result_retries_with_widened_start_and_finds_bars(
        self, use_case, provider, repository
    ):
        # Narrow request range (e.g. Sat/Sun into Mon pre-market) has no
        # bars; a bar from 5 calendar days earlier (a real trading day)
        # only becomes visible once the window is widened.
        provider.set_bars(
            "AAPL",
            [
                HistoricalPriceBar(
                    symbol="AAPL",
                    date=date(2026, 8, 12),
                    interval=PriceInterval.ONE_MINUTE,
                    open=Decimal("100"),
                    high=Decimal("101"),
                    low=Decimal("99"),
                    close=Decimal("100.5"),
                    adjusted_close=None,
                    volume=10,
                )
            ],
        )

        result = await use_case.execute(
            GetHistoricalPricesInput(
                symbol="AAPL",
                start_date=date(2026, 8, 16),
                end_date=date(2026, 8, 17),
                interval="ONE_MINUTE",
            )
        )

        assert provider.call_count == 2  # narrow attempt, then widened retry
        assert len(result.bars) == 1
        assert result.bars[0].close == 100.5
        assert repository.upsert_call_count == 0  # intraday never persisted

    async def test_bars_found_on_first_try_never_triggers_a_widened_retry(
        self, use_case, provider
    ):
        provider.set_bars(
            "BTCUSD",
            [
                HistoricalPriceBar(
                    symbol="BTCUSD",
                    date=date(2026, 8, 17),
                    interval=PriceInterval.ONE_MINUTE,
                    open=Decimal("60000"),
                    high=Decimal("60100"),
                    low=Decimal("59900"),
                    close=Decimal("60050"),
                    adjusted_close=None,
                    volume=1,
                )
            ],
        )

        result = await use_case.execute(
            GetHistoricalPricesInput(
                symbol="BTCUSD",
                start_date=date(2026, 8, 16),
                end_date=date(2026, 8, 17),
                interval="ONE_MINUTE",
            )
        )

        assert provider.call_count == 1  # no widened retry needed
        assert len(result.bars) == 1

    async def test_still_empty_after_widened_retry_gives_up_with_exactly_two_calls(
        self, use_case, provider
    ):
        # No bars set for this symbol at all -- both the narrow and the
        # widened attempt come back empty; the use case must NOT keep
        # retrying indefinitely.
        result = await use_case.execute(
            GetHistoricalPricesInput(
                symbol="NEWLISTING",
                start_date=date(2026, 8, 16),
                end_date=date(2026, 8, 17),
                interval="ONE_MINUTE",
            )
        )

        assert provider.call_count == 2
        assert result.bars == []

    async def test_empty_daily_result_does_not_trigger_the_intraday_widen_retry(
        self, use_case, provider
    ):
        # DAILY goes through the cache-aside/_fetch_coalesced path, not
        # the intraday branch -- an empty provider result there must
        # stay a single call, never the widen-and-retry behavior meant
        # only for the intraday weekend-gap case.
        result = await use_case.execute(
            GetHistoricalPricesInput(
                symbol="NEWLISTING",
                start_date=date(2026, 8, 16),
                end_date=date(2026, 8, 17),
                interval="DAILY",
            )
        )

        assert provider.call_count == 1
        assert result.bars == []


class TestGetHistoricalMarketDataUseCase:
    async def test_fetches_from_provider_on_cache_miss(self, use_case, provider):
        provider.set_bars("AAPL", [_bar(1, "100"), _bar(2, "101")])

        result = await use_case.execute(
            GetHistoricalPricesInput(
                symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 1, 2)
            )
        )

        assert len(result.bars) == 2
        assert provider.call_count == 1

    async def test_second_call_uses_cached_repository_data_not_provider(
        self, use_case, provider
    ):
        provider.set_bars("AAPL", [_bar(1, "100"), _bar(2, "101")])
        input_data = GetHistoricalPricesInput(
            symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 1, 2)
        )

        await use_case.execute(input_data)
        await use_case.execute(input_data)

        assert provider.call_count == 1

    async def test_provider_unavailable_propagates(self, use_case, provider):
        provider.mark_unavailable("AAPL")

        with pytest.raises(HistoricalDataProviderUnavailableError):
            await use_case.execute(
                GetHistoricalPricesInput(
                    symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 1, 2)
                )
            )

    async def test_invalid_date_range_is_rejected(self, use_case):
        with pytest.raises(InvalidHistoricalRangeError):
            await use_case.execute(
                GetHistoricalPricesInput(
                    symbol="AAPL", start_date=date(2026, 1, 10), end_date=date(2026, 1, 1)
                )
            )

    async def test_oversized_range_is_rejected(self, use_case):
        start = date(2000, 1, 1)
        end = start + timedelta(days=MAX_RANGE_DAYS + 10)

        with pytest.raises(InvalidHistoricalRangeError):
            await use_case.execute(
                GetHistoricalPricesInput(symbol="AAPL", start_date=start, end_date=end)
            )

    async def test_invalid_symbol_is_rejected(self, use_case):
        with pytest.raises(InvalidSymbolError):
            await use_case.execute(
                GetHistoricalPricesInput(
                    symbol="", start_date=date(2026, 1, 1), end_date=date(2026, 1, 2)
                )
            )

    async def test_malformed_provider_data_is_rejected(self, use_case, provider):
        bad_bar = HistoricalPriceBar(
            symbol="AAPL",
            date=date(2026, 1, 1),
            interval=PriceInterval.DAILY,
            open=Decimal("100"),
            high=Decimal("50"),  # high < low -- rusak
            low=Decimal("90"),
            close=Decimal("95"),
            adjusted_close=Decimal("95"),
            volume=1000,
        )
        provider.set_bars("AAPL", [bad_bar])

        with pytest.raises(InvalidPriceBarError):
            await use_case.execute(
                GetHistoricalPricesInput(
                    symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 1, 1)
                )
            )

    async def test_empty_provider_result_returns_empty_list(self, use_case, provider):
        provider.set_bars("AAPL", [])

        result = await use_case.execute(
            GetHistoricalPricesInput(
                symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 1, 2)
            )
        )

        assert result.bars == []

    async def test_deterministic_result_for_same_input(self, use_case, provider):
        provider.set_bars("AAPL", [_bar(1, "100"), _bar(2, "101")])
        input_data = GetHistoricalPricesInput(
            symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 1, 2)
        )

        first = await use_case.execute(input_data)
        second = await use_case.execute(input_data)

        assert [b.close for b in first.bars] == [b.close for b in second.bars]


class TestGetReturnSeriesUseCase:
    @pytest.fixture
    def return_series_use_case(self, use_case) -> GetReturnSeriesUseCase:
        return GetReturnSeriesUseCase(use_case)

    async def test_computes_simple_returns_from_historical_data(
        self, return_series_use_case, provider
    ):
        provider.set_bars("AAPL", [_bar(1, "100"), _bar(2, "110")])

        result = await return_series_use_case.execute(
            GetReturnSeriesInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 2),
                return_type=ReturnType.SIMPLE,
            )
        )

        assert result.returns[0] == pytest.approx(0.10)
        assert result.dates == [date(2026, 1, 2)]

    async def test_computes_log_returns(self, return_series_use_case, provider):
        import math

        provider.set_bars("AAPL", [_bar(1, "100"), _bar(2, "110")])

        result = await return_series_use_case.execute(
            GetReturnSeriesInput(
                symbol="AAPL",
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 2),
                return_type=ReturnType.LOG,
            )
        )

        assert result.returns[0] == pytest.approx(math.log(1.1))

    async def test_insufficient_data_raises_error(self, return_series_use_case, provider):
        provider.set_bars("AAPL", [_bar(1, "100")])

        with pytest.raises(InvalidPriceSeriesError):
            await return_series_use_case.execute(
                GetReturnSeriesInput(
                    symbol="AAPL", start_date=date(2026, 1, 1), end_date=date(2026, 1, 1)
                )
            )

    async def test_adjusted_close_not_substituted_when_missing(
        self, return_series_use_case, provider
    ):
        bar_without_adjusted = HistoricalPriceBar(
            symbol="AAPL",
            date=date(2026, 1, 1),
            interval=PriceInterval.DAILY,
            open=Decimal("100"),
            high=Decimal("100"),
            low=Decimal("100"),
            close=Decimal("100"),
            adjusted_close=None,
            volume=1000,
        )
        provider.set_bars("AAPL", [bar_without_adjusted, _bar(2, "110")])

        with pytest.raises(InvalidPriceSeriesError):
            await return_series_use_case.execute(
                GetReturnSeriesInput(
                    symbol="AAPL",
                    start_date=date(2026, 1, 1),
                    end_date=date(2026, 1, 2),
                    price_field=PriceField.ADJUSTED_CLOSE,
                )
            )
