// M22 Phase 2 regression tests: mergeLiveCandleIntoBars (extracted from
// MarketPriceChart._mergeBars so it's directly unit-testable).
//
// Confirmed bug fixed here: a live candle whose bucket is OLDER than
// the last historical bar (e.g. _historicalRefreshTimer refetched and
// the REST response already contains a closed bar for a bucket the
// WebSocket candle stream hasn't advanced past yet) used to be
// APPENDED after the newer historical bar, breaking the
// strictly-increasing-by-date ordering the chart's index-based X axis
// depends on. It must now be dropped instead.

import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/market_data/domain/live_candle.dart';
import 'package:quantedge_app/features/market_data/domain/price_bar.dart';
import 'package:quantedge_app/features/markets/presentation/widgets/market_price_chart.dart';

PriceBar _bar(DateTime date, {double close = 100}) => PriceBar(
      date: date,
      open: close,
      high: close,
      low: close,
      close: close,
      adjustedClose: null,
      volume: 1000,
    );

LiveCandle _live(DateTime bucketStart, {double close = 100, bool closed = false}) => LiveCandle(
      symbol: 'BINANCE:BTCUSDT',
      timeframe: '1m',
      bucketStart: bucketStart,
      open: close,
      high: close,
      low: close,
      close: close,
      volume: 1,
      closed: closed,
    );

void main() {
  final t0 = DateTime.utc(2026, 1, 1, 0, 0);
  final t1 = DateTime.utc(2026, 1, 1, 0, 1);
  final t2 = DateTime.utc(2026, 1, 1, 0, 2);

  test('no live candle returns historical bars unchanged', () {
    final bars = [_bar(t0), _bar(t1)];
    final result = mergeLiveCandleIntoBars(bars, null);
    expect(result, bars);
  });

  test('live candle for the same bucket as the last bar replaces it in place', () {
    final bars = [_bar(t0, close: 100), _bar(t1, close: 105)];
    final live = _live(t1, close: 110);

    final result = mergeLiveCandleIntoBars(bars, live);

    expect(result.length, 2);
    expect(result.last.date, t1);
    expect(result.last.close, 110);
  });

  test('live candle for a NEW bucket after the last bar is appended', () {
    final bars = [_bar(t0, close: 100), _bar(t1, close: 105)];
    final live = _live(t2, close: 108);

    final result = mergeLiveCandleIntoBars(bars, live);

    expect(result.length, 3);
    expect(result.last.date, t2);
    expect(result.last.close, 108);
  });

  test('CONFIRMED BUG FIX: a stale live candle older than the last historical bar is dropped, not appended', () {
    // Historical refetch already advanced past this bucket (t1 is now
    // the last historical bar); the live stream's candle for t0 is stale.
    final bars = [_bar(t0, close: 100), _bar(t1, close: 105)];
    final staleLive = _live(t0, close: 999); // t0 is BEFORE the last bar (t1)

    final result = mergeLiveCandleIntoBars(bars, staleLive);

    // Must be untouched -- no duplicate, no out-of-order append.
    expect(result.length, 2);
    expect(result, bars);
    expect(result.last.date, t1);
    expect(result.last.close, 105); // NOT overwritten by the stale candle
  });

  test('stale live candle never breaks strictly-increasing-by-date ordering', () {
    final bars = [_bar(t0), _bar(t1), _bar(t2)];
    final staleLive = _live(t1, close: 777); // older than the last bar (t2)

    final result = mergeLiveCandleIntoBars(bars, staleLive);

    for (var i = 1; i < result.length; i++) {
      expect(
        result[i].date.isAfter(result[i - 1].date),
        isTrue,
        reason: 'bars must remain strictly increasing by date after merge',
      );
    }
  });

  test('empty historical bars with a live candle appends it as the only bar', () {
    final live = _live(t0, close: 42);
    final result = mergeLiveCandleIntoBars([], live);

    expect(result.length, 1);
    expect(result.first.close, 42);
  });

  test('closed=true live candle for the same bucket still replaces (closed flag is not read by the merge)', () {
    final bars = [_bar(t0), _bar(t1, close: 100)];
    final live = _live(t1, close: 150, closed: true);

    final result = mergeLiveCandleIntoBars(bars, live);

    expect(result.last.close, 150);
  });
}
