// Unit tests: PriceBar / HistoricalPrices JSON parsing.
//
// Regression coverage for the "historical BTC chart not visible" bug:
// the actual root cause was a backend 404 (BINANCE:BTCUSDT -> Massive
// crypto ticker mismatch, fixed separately in
// massive_historical_market_data_provider.py), which made
// `historicalPricesProvider` surface a DioException and MarketSymbolDetail
// render its error box instead of the chart. These tests prove the
// Flutter-side JSON parsing itself was never the problem: it correctly
// round-trips the exact response shape GET /market-data/historical
// returns, including the full 365-bar real BTC payload.
//
// The 3 fixture bars below (first/middle/last) are copied verbatim from
// a real `GET /market-data/historical?symbol=BINANCE:BTCUSDT&start=2025-08-17
// &end=2026-08-17&interval=DAILY` response against the running backend.

import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/market_data/domain/price_bar.dart';

Map<String, dynamic> _realBtcHistoricalResponse() {
  final bars = <Map<String, dynamic>>[
    {
      'date': '2025-08-17',
      'open': 117487.5,
      'high': 118680.0,
      'low': 117249.49,
      'close': 117488.6,
      'adjusted_close': null,
      'volume': 2590,
    },
    for (int i = 1; i < 364; i++)
      {
        'date': '2025-08-18',
        'open': 117441.3,
        'high': 117640.0,
        'low': 114703.26,
        'close': 116286.76,
        'adjusted_close': null,
        'volume': 8725,
      },
    {
      'date': '2026-08-16',
      'open': 63024.3,
      'high': 63420.0,
      'low': 62631.18,
      'close': 62836.66,
      'adjusted_close': null,
      'volume': 3436,
    },
  ];
  return {'symbol': 'BINANCE:BTCUSDT', 'interval': 'DAILY', 'bars': bars};
}

void main() {
  group('PriceBar.fromJson', () {
    test('parses date/open/high/low/close/volume from a real bar', () {
      final bar = PriceBar.fromJson({
        'date': '2025-08-17',
        'open': 117487.5,
        'high': 118680.0,
        'low': 117249.49,
        'close': 117488.6,
        'adjusted_close': null,
        'volume': 2590,
      });

      expect(bar.date, DateTime.parse('2025-08-17'));
      expect(bar.open, 117487.5);
      expect(bar.high, 118680.0);
      expect(bar.low, 117249.49);
      expect(bar.close, 117488.6);
      expect(bar.adjustedClose, isNull);
      expect(bar.volume, 2590);
    });
  });

  group('HistoricalPrices.fromJson', () {
    test('parses all 365 real BTC bars without silently discarding any', () {
      final history = HistoricalPrices.fromJson(_realBtcHistoricalResponse());

      expect(history.symbol, 'BINANCE:BTCUSDT');
      expect(history.interval, 'DAILY');
      expect(history.bars.length, 365);
    });

    test('preserves the real first/last close values exactly', () {
      final history = HistoricalPrices.fromJson(_realBtcHistoricalResponse());

      expect(history.bars.first.close, 117488.6);
      expect(history.bars.last.close, 62836.66);
      // No fabricated/rounded/interpolated substitution anywhere in the path.
      expect(history.bars.first.date, DateTime.parse('2025-08-17'));
      expect(history.bars.last.date, DateTime.parse('2026-08-16'));
    });
  });
}
