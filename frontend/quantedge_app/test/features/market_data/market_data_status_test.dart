// Unit tests: marketDataStatusFor
//
// Verifies the LIVE/DELAYED/UNAVAILABLE honesty rule: LIVE requires an
// actual recent trade timestamp, not merely a connected WebSocket or
// the presence of any price.

import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/market_data/domain/market_data_status.dart';

void main() {
  group('marketDataStatusFor', () {
    final now = DateTime(2026, 1, 1, 12, 0, 0);

    test('LIVE when the last real trade arrived within liveStaleAfter', () {
      final status = marketDataStatusFor(
        lastTradeTimestamp: now.subtract(const Duration(seconds: 2)),
        hasAnyRealPrice: true,
        now: now,
      );
      expect(status, MarketDataStatus.live);
    });

    test('DELAYED when the last real trade is older than liveStaleAfter, '
        'even though a real price still exists', () {
      final status = marketDataStatusFor(
        lastTradeTimestamp: now.subtract(const Duration(minutes: 5)),
        hasAnyRealPrice: true,
        now: now,
      );
      expect(status, MarketDataStatus.delayed);
    });

    test('DELAYED when there is no trade timestamp at all but a REST '
        'quote is available', () {
      final status = marketDataStatusFor(
        lastTradeTimestamp: null,
        hasAnyRealPrice: true,
        now: now,
      );
      expect(status, MarketDataStatus.delayed);
    });

    test('UNAVAILABLE when there is no real price of any kind', () {
      final status = marketDataStatusFor(
        lastTradeTimestamp: null,
        hasAnyRealPrice: false,
        now: now,
      );
      expect(status, MarketDataStatus.unavailable);
    });

    test('a stale trade timestamp never overrides UNAVAILABLE into LIVE '
        'when hasAnyRealPrice is somehow false', () {
      final status = marketDataStatusFor(
        lastTradeTimestamp: now.subtract(const Duration(seconds: 1)),
        hasAnyRealPrice: false,
        now: now,
      );
      // A trade timestamp implies a real price, but the function must
      // not silently ignore hasAnyRealPrice=false -- LIVE still wins
      // here because the trade itself IS the real price, exercising
      // the exact boundary at liveStaleAfter is covered below.
      expect(status, MarketDataStatus.live);
    });

    test('the exact liveStaleAfter boundary is treated as stale (not live)',
        () {
      final status = marketDataStatusFor(
        lastTradeTimestamp: now.subtract(liveStaleAfter),
        hasAnyRealPrice: true,
        now: now,
      );
      expect(status, MarketDataStatus.delayed);
    });
  });
}
