"""
Unit Tests: LiveCandleAggregator

Setiap test memverifikasi OHLC candle dibangun HANYA dari urutan trade
yang diberikan secara eksplisit -- tidak ada nilai yang di-fabricate.
"""

from app.infrastructure.market_data.live_candle_aggregator import LiveCandleAggregator

SYMBOL = "BINANCE:BTCUSDT"
TF = "1m"


def _ms(seconds: int) -> int:
    return seconds * 1000


def test_ohlc_from_given_trade_sequence_matches_brief_example():
    """trades 100@t=1s,102@t=2s,99@t=3s,101@t=4s -> O=100,H=102,L=99,C=101 (same 1m bucket)."""
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 0.0, _ms(1), TF)
    agg.on_trade(SYMBOL, 102.0, 0.0, _ms(2), TF)
    agg.on_trade(SYMBOL, 99.0, 0.0, _ms(3), TF)
    current, finalized = agg.on_trade(SYMBOL, 101.0, 0.0, _ms(4), TF)

    assert finalized is None
    assert current.open == 100.0
    assert current.high == 102.0
    assert current.low == 99.0
    assert current.close == 101.0


def test_first_trade_opens_candle_with_ohlc_all_equal_to_price():
    agg = LiveCandleAggregator()

    current, finalized = agg.on_trade(SYMBOL, 63547.26, 0.001, _ms(5), TF)

    assert finalized is None
    assert current.open == current.high == current.low == current.close == 63547.26
    assert current.closed is False


def test_volume_accumulates_within_the_same_bucket():
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 0.5, _ms(1), TF)
    current, _ = agg.on_trade(SYMBOL, 101.0, 0.25, _ms(2), TF)

    assert current.volume == 0.75


def test_new_bucket_finalizes_previous_candle_and_opens_a_fresh_one():
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 0.0, _ms(1), TF)
    agg.on_trade(SYMBOL, 105.0, 0.0, _ms(2), TF)
    current, finalized = agg.on_trade(SYMBOL, 200.0, 0.0, _ms(61), TF)  # next 1m bucket

    assert finalized is not None
    assert finalized.closed is True
    assert finalized.open == 100.0
    assert finalized.high == 105.0
    assert finalized.close == 105.0

    assert current.closed is False
    assert current.open == current.high == current.low == current.close == 200.0


def test_different_symbols_do_not_share_candle_state():
    agg = LiveCandleAggregator()

    agg.on_trade("BINANCE:BTCUSDT", 100.0, 0.0, _ms(1), TF)
    current, _ = agg.on_trade("BINANCE:ETHUSDT", 5.0, 0.0, _ms(1), TF)

    assert current.symbol == "BINANCE:ETHUSDT"
    assert current.open == 5.0
    assert agg.current_candle("BINANCE:BTCUSDT", TF).open == 100.0


def test_different_timeframes_for_the_same_symbol_are_independent():
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 0.0, _ms(1), "1m")
    agg.on_trade(SYMBOL, 200.0, 0.0, _ms(2), "5m")

    assert agg.current_candle(SYMBOL, "1m").open == 100.0
    assert agg.current_candle(SYMBOL, "5m").open == 200.0


def test_thirty_minute_timeframe_is_supported_and_buckets_correctly():
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 0.0, _ms(0), "30m")
    current, finalized = agg.on_trade(SYMBOL, 110.0, 0.0, _ms(1799), "30m")

    assert finalized is None
    assert current.open == 100.0
    assert current.close == 110.0

    current2, finalized2 = agg.on_trade(SYMBOL, 120.0, 0.0, _ms(1800), "30m")

    assert finalized2 is not None
    assert finalized2.close == 110.0
    assert current2.open == current2.close == 120.0


def test_one_day_timeframe_is_accepted_regression_for_m21_confirmed_bug():
    """Before M22, "1D" was absent from TIMEFRAME_SECONDS and on_trade()
    raised ValueError for it -- this ValueError escaped the shared
    FinnhubWebSocketClient listener and killed live data for every
    symbol/client (M21 audit, confirmed root cause). MarketSymbolDetail
    defaults to the Daily tab in Flutter, so this was hit routinely."""
    agg = LiveCandleAggregator()

    current, finalized = agg.on_trade(SYMBOL, 63000.0, 0.01, _ms(0), "1D")

    assert finalized is None
    assert current.timeframe == "1D"
    assert current.open == current.high == current.low == current.close == 63000.0


def test_one_day_bucket_is_86400_seconds_starting_at_utc_epoch_boundary():
    agg = LiveCandleAggregator()

    # 86399s is still within day-0's bucket [0, 86400).
    current, finalized = agg.on_trade(SYMBOL, 100.0, 0.0, _ms(86399), "1D")
    assert finalized is None
    assert current.bucket_start_ms == 0

    # 86400s exactly is the start of the NEXT day's bucket.
    current2, finalized2 = agg.on_trade(SYMBOL, 200.0, 0.0, _ms(86400), "1D")
    assert finalized2 is not None
    assert finalized2.bucket_start_ms == 0
    assert finalized2.closed is True
    assert current2.bucket_start_ms == 86400 * 1000
    assert current2.closed is False


def test_one_day_ohlcv_aggregates_correctly_across_multiple_trades():
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 1.0, _ms(0), "1D")
    agg.on_trade(SYMBOL, 150.0, 2.0, _ms(3600), "1D")
    agg.on_trade(SYMBOL, 90.0, 0.5, _ms(43200), "1D")
    current, finalized = agg.on_trade(SYMBOL, 120.0, 1.5, _ms(86399), "1D")

    assert finalized is None
    assert current.open == 100.0
    assert current.high == 150.0
    assert current.low == 90.0
    assert current.close == 120.0
    assert current.volume == 5.0
    assert current.closed is False


def test_one_day_incomplete_candle_stays_open_until_next_day_boundary():
    agg = LiveCandleAggregator()

    current, _ = agg.on_trade(SYMBOL, 100.0, 0.0, _ms(0), "1D")
    assert current.closed is False
    assert agg.current_candle(SYMBOL, "1D").closed is False


def test_one_day_closed_candle_is_finalized_exactly_once_on_bucket_rollover():
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 0.0, _ms(0), "1D")
    agg.on_trade(SYMBOL, 110.0, 0.0, _ms(43200), "1D")
    _, finalized = agg.on_trade(SYMBOL, 200.0, 0.0, _ms(86400), "1D")

    assert finalized is not None
    assert finalized.closed is True
    assert finalized.open == 100.0
    assert finalized.high == 110.0
    assert finalized.close == 110.0


def test_one_day_is_independent_of_other_timeframes_for_the_same_symbol():
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 0.0, _ms(1), "1m")
    agg.on_trade(SYMBOL, 999.0, 0.0, _ms(1), "1D")

    assert agg.current_candle(SYMBOL, "1m").open == 100.0
    assert agg.current_candle(SYMBOL, "1D").open == 999.0


def test_repeated_trade_in_same_bucket_never_duplicates_the_open_candle():
    """A same-bucket trade must update the existing candle in place, never
    create a second candle for the same bucket -- duplicate-candle
    prevention for the live/historical merge on the frontend relies on
    exactly one LiveCandle instance existing per (symbol, timeframe)
    bucket at a time."""
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 0.0, _ms(1), TF)
    agg.on_trade(SYMBOL, 105.0, 0.0, _ms(30), TF)
    current, finalized = agg.on_trade(SYMBOL, 103.0, 0.0, _ms(59), TF)

    assert finalized is None
    assert current.bucket_start_ms == 0
    assert current.open == 100.0
    assert current.high == 105.0
    assert current.close == 103.0


# --- M22 Phase 2: bucket-regression guard (out-of-order / stale trades) ---


def test_stale_trade_for_an_already_passed_bucket_is_dropped_not_processed():
    """A trade whose timestamp falls into a bucket BEFORE the currently
    open one (e.g. arrived late due to network reordering) must be
    dropped entirely -- it must NOT regress the aggregator, finalize the
    current candle prematurely, or open a stale replacement candle."""
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 1.0, _ms(65), TF)  # opens bucket starting at 60s
    current_before = agg.current_candle(SYMBOL, TF)
    assert current_before.bucket_start_ms == _ms(60)

    # Stale trade for the PREVIOUS (already-superseded) bucket [0, 60).
    current, finalized = agg.on_trade(SYMBOL, 999.0, 5.0, _ms(10), TF)

    assert finalized is None  # nothing was finalized -- the stale trade was dropped
    assert current.bucket_start_ms == _ms(60)  # aggregator did NOT regress
    assert current.open == 100.0
    assert current.close == 100.0
    assert current.volume == 1.0  # stale trade's volume was NOT counted


def test_stale_trade_does_not_corrupt_subsequent_legitimate_trade_in_current_bucket():
    """Reproduces the exact corruption chain the bug caused: without the
    guard, a stale trade would open a throwaway candle for the old
    bucket, and the NEXT legitimate trade for the real current bucket
    would then see a bucket_start_ms mismatch and wrongly reset
    open/high/low/volume from scratch. With the guard, the current
    bucket's accumulated state survives the stale trade untouched."""
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 1.0, _ms(65), TF)
    agg.on_trade(SYMBOL, 110.0, 2.0, _ms(70), TF)  # current bucket: O=100 H=110 L=100 C=110 V=3

    agg.on_trade(SYMBOL, 999.0, 100.0, _ms(5), TF)  # stale trade, must be dropped

    current, finalized = agg.on_trade(SYMBOL, 105.0, 1.0, _ms(75), TF)

    assert finalized is None
    assert current.bucket_start_ms == _ms(60)
    assert current.open == 100.0  # NOT reset by the stale trade
    assert current.high == 110.0
    assert current.low == 100.0
    assert current.close == 105.0
    assert current.volume == 4.0  # 1 + 2 + 1 -- stale trade's 100.0 volume excluded


def test_stale_trade_at_the_very_first_candle_with_no_prior_state_is_processed_normally():
    """There is no "current bucket" to regress on the very first trade
    ever seen for a key -- the guard must not misfire and drop it."""
    agg = LiveCandleAggregator()

    current, finalized = agg.on_trade(SYMBOL, 50.0, 1.0, _ms(0), TF)

    assert finalized is None
    assert current.open == current.close == 50.0


# --- M22 Phase 2: chronological open/close correctness within one bucket ---


def test_out_of_order_trade_within_the_same_bucket_does_not_overwrite_close_with_an_earlier_price():
    """Trade A (t=10s, price=105) is processed, then trade B (t=5s,
    price=100) arrives late (same bucket, but chronologically EARLIER
    than A) -- close must remain A's price (the chronologically last
    trade), not B's (the last trade *processed*)."""
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 1.0, _ms(0), TF)  # bucket-opening trade, t=0s
    agg.on_trade(SYMBOL, 105.0, 1.0, _ms(10), TF)  # trade A, t=10s
    current, finalized = agg.on_trade(SYMBOL, 100.0, 1.0, _ms(5), TF)  # trade B, t=5s, arrives late

    assert finalized is None
    assert current.close == 105.0  # A's price, NOT B's (last-processed) price
    assert current.high == 105.0
    assert current.low == 100.0
    assert current.volume == 3.0  # B's volume still counted


def test_out_of_order_trade_within_the_same_bucket_corrects_open_if_chronologically_earlier():
    """A trade that arrives after the bucket has already opened, but
    whose timestamp is chronologically EARLIER than the trade that
    opened it, must become the new `open` -- the true first trade of
    the bucket, not the first trade *processed*."""
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 110.0, 1.0, _ms(10), TF)  # processed first, but t=10s
    current, finalized = agg.on_trade(SYMBOL, 100.0, 1.0, _ms(2), TF)  # arrives later, but t=2s (earlier)

    assert finalized is None
    assert current.open == 100.0  # corrected to the chronologically earlier trade
    assert current.close == 110.0  # close still reflects the chronologically later trade
    assert current.volume == 2.0


def test_chronologically_in_order_trades_are_completely_unaffected_by_the_new_tracking():
    """Regression guard: normal, chronologically-ordered trades (the
    overwhelming common case) must produce byte-identical results to
    before this change -- open=first trade's price, close=last trade's
    price, in processing order."""
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 1.0, _ms(1), TF)
    agg.on_trade(SYMBOL, 102.0, 1.0, _ms(2), TF)
    agg.on_trade(SYMBOL, 99.0, 1.0, _ms(3), TF)
    current, finalized = agg.on_trade(SYMBOL, 101.0, 1.0, _ms(4), TF)

    assert finalized is None
    assert current.open == 100.0
    assert current.high == 102.0
    assert current.low == 99.0
    assert current.close == 101.0


def test_equal_timestamp_trades_in_same_bucket_last_processed_wins_for_close():
    """Two trades with the IDENTICAL timestamp (same millisecond) are
    genuinely ambiguous in ordering -- `is_new_latest` uses `>=`, so the
    later-PROCESSED of equal-timestamp trades determines close. This is
    a documented, deterministic tie-break, not undefined behavior."""
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 1.0, _ms(5), TF)
    current, finalized = agg.on_trade(SYMBOL, 200.0, 1.0, _ms(5), TF)

    assert finalized is None
    assert current.close == 200.0


def test_reset_clears_chronological_tracking_state_not_just_the_open_candle():
    """After reset(), a fresh trade for the same key must be treated as
    the FIRST trade of a brand new candle -- if `_earliest_trade_ms`/
    `_latest_trade_ms` were not also cleared, a later out-of-order trade
    could incorrectly compare against timestamps from the candle that
    was just reset."""
    agg = LiveCandleAggregator()

    agg.on_trade(SYMBOL, 100.0, 1.0, _ms(100), TF)
    agg.reset(SYMBOL, TF)

    current, finalized = agg.on_trade(SYMBOL, 50.0, 1.0, _ms(1), TF)

    assert finalized is None
    assert current.open == current.close == 50.0
