// Regression test: "1m chart blank" root cause.
//
// GET /market-data/historical only accepts date-only `start`/`end`
// (see backend market_data_router.py) -- MarketDataRepository.
// getHistoricalPrices truncates the time-of-day component before
// sending the request. Any timeframe whose lookback Duration is under
// 24 hours can therefore have `start` and `end` collapse onto the SAME
// calendar date depending on what time of day the fetch happens to run
// -- the vendor is then asked for intraday bars covering exactly one
// calendar day, which is frequently empty (e.g. before that day's
// trading session has started).
//
// `1m` used to be the ONLY timeframe with a sub-24h lookback (6 hours),
// so it was the only one exposed to this: for ~75% of any given day,
// `now - 6h` falls on the same calendar date as `now`. Every other
// timeframe's lookback is already >= 2 days, so this never happened to
// them -- which is exactly why only 1m appeared broken while 5m/15m/
// 30m/1h/4h/1D kept working.
//
// This test proves the fix (`historicalLookbackFor`) by checking, for
// every timeframe and every minute of a full 24h day, that the
// resulting `start` and `end` DATES (not datetimes) never collapse to
// the same calendar day.

import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/market_data/domain/price_bar.dart';
import 'package:quantedge_app/features/market_data/presentation/providers/market_data_provider.dart';

DateTime _dateOnly(DateTime d) => DateTime(d.year, d.month, d.day);

void main() {
  group('historicalLookbackFor date-range collapse regression', () {
    for (final tf in ChartTimeframe.values) {
      test(
          '${tf.wsTimeframe}: start/end never collapse to the same calendar '
          'date, for any time of day', () {
        final lookback = historicalLookbackFor(tf);
        var collapsedAt = <DateTime>[];

        for (var minuteOfDay = 0; minuteOfDay < 1440; minuteOfDay++) {
          final end = DateTime(2026, 8, 17).add(Duration(minutes: minuteOfDay));
          final start = end.subtract(lookback);
          if (_dateOnly(start) == _dateOnly(end)) {
            collapsedAt.add(end);
          }
        }

        expect(collapsedAt, isEmpty,
            reason:
                '${tf.wsTimeframe} lookback ($lookback) collapses start/end '
                'to the same calendar date for ${collapsedAt.length}/1440 '
                'times of day (e.g. ${collapsedAt.isNotEmpty ? collapsedAt.first : ''}) '
                '-- the backend only accepts date-granularity start/end, so '
                'this would request a single-day intraday range, which is '
                'often empty.');
      });
    }

    test('1m specifically used to collapse ~75% of the day before the fix', () {
      // Documents the exact old, broken value so a future "optimization"
      // can't silently reintroduce it without this test catching it.
      const oldBrokenLookback = Duration(hours: 6);
      var collapsedCount = 0;
      for (var minuteOfDay = 0; minuteOfDay < 1440; minuteOfDay++) {
        final end = DateTime(2026, 8, 17).add(Duration(minutes: minuteOfDay));
        final start = end.subtract(oldBrokenLookback);
        if (_dateOnly(start) == _dateOnly(end)) collapsedCount++;
      }
      expect(collapsedCount, greaterThan(1000));

      // The fixed lookback must not exhibit this.
      final fixedLookback = historicalLookbackFor(ChartTimeframe.oneMinute);
      expect(fixedLookback, greaterThan(const Duration(hours: 24)));
    });
  });
}
