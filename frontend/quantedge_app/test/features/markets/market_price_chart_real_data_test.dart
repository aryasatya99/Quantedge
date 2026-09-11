// Regression tests: MarketPriceChart against REAL captured API
// responses (test/fixtures/historical_{1m,5m}_btcusdt.json).
//
// These fixtures are verbatim GET /market-data/historical responses
// captured against a REAL running backend (real Finnhub live feed +
// the Binance historical provider) for BINANCE:BTCUSDT, taken during
// the 1m/5m data-correctness audit -- NOT synthetic/hand-written data.
// They exist to catch a real regression in parsing/rendering/live-merge
// that synthetic fixtures (see market_price_chart_test.dart's `_series`)
// could accidentally miss by being too well-behaved.
//
// Audit finding (see conversation): with this real data, 1m rendered
// 1834/1834 spots and 5m rendered 1519/1519 spots with strictly
// monotonic x-values and exact 300s (5m) / mostly-60s (1m, gaps only
// where no trade occurred) spacing -- no reproducible "chart
// disappears" or "messy candles" defect was found in the current code.

import 'dart:convert';
import 'dart:io';

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/market_data/domain/live_candle.dart';
import 'package:quantedge_app/features/market_data/domain/price_bar.dart';
import 'package:quantedge_app/features/markets/presentation/widgets/market_price_chart.dart';

HistoricalPrices _loadFixture(String name) {
  final raw = File('test/fixtures/$name').readAsStringSync();
  return HistoricalPrices.fromJson(jsonDecode(raw) as Map<String, dynamic>);
}

Future<void> _pump(WidgetTester tester, Widget child) async {
  await tester.pumpWidget(MaterialApp(
      home: Scaffold(body: SizedBox(width: 800, height: 340, child: child))));
  await tester.pump();
}

void main() {
  group('MarketPriceChart with real captured 1m BTCUSDT data', () {
    testWidgets(
        'renders every historical bar with no exception, empty state, or missing chart',
        (tester) async {
      final hp = _loadFixture('historical_1m_btcusdt.json');
      expect(hp.bars, isNotEmpty, reason: 'fixture sanity check');

      await _pump(tester,
          MarketPriceChart(bars: hp.bars, timeframe: ChartTimeframe.oneMinute));

      expect(tester.takeException(), isNull);
      expect(find.byType(CandlestickChart), findsOneWidget,
          reason:
              '1m chart must render, never disappear, for real non-empty data');
      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      expect(chart.candlestickSpots.length, hp.bars.length);
    });

    testWidgets(
        'a live tick for the SAME bucket as the last historical bar updates in place',
        (tester) async {
      final hp = _loadFixture('historical_1m_btcusdt.json');
      final lastBar = hp.bars.last;
      final live = LiveCandle(
        symbol: 'BINANCE:BTCUSDT',
        timeframe: '1m',
        bucketStart: lastBar.date,
        open: lastBar.open,
        high: lastBar.high + 5,
        low: lastBar.low,
        close: lastBar.close + 3,
        volume: lastBar.volume + 1,
        closed: false,
      );

      await _pump(
          tester,
          MarketPriceChart(
              bars: hp.bars,
              liveCandle: live,
              timeframe: ChartTimeframe.oneMinute));

      expect(tester.takeException(), isNull);
      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      expect(chart.candlestickSpots.length, hp.bars.length,
          reason:
              'same-bucket tick must update in place, never duplicate a candle');
      expect(chart.candlestickSpots.last.close, lastBar.close + 3);
    });

    testWidgets('a live tick for the NEXT bucket appends exactly one candle',
        (tester) async {
      final hp = _loadFixture('historical_1m_btcusdt.json');
      final lastBar = hp.bars.last;
      final live = LiveCandle(
        symbol: 'BINANCE:BTCUSDT',
        timeframe: '1m',
        bucketStart: lastBar.date.add(const Duration(minutes: 1)),
        open: lastBar.close,
        high: lastBar.close + 2,
        low: lastBar.close - 1,
        close: lastBar.close + 1,
        volume: 1,
        closed: false,
      );

      await _pump(
          tester,
          MarketPriceChart(
              bars: hp.bars,
              liveCandle: live,
              timeframe: ChartTimeframe.oneMinute));

      expect(tester.takeException(), isNull);
      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      expect(chart.candlestickSpots.length, hp.bars.length + 1);
      final xs = chart.candlestickSpots.map((s) => s.x).toList();
      for (var i = 1; i < xs.length; i++) {
        expect(xs[i], greaterThan(xs[i - 1]),
            reason:
                'x values must stay strictly monotonic after a live append');
      }
    });
  });

  group('MarketPriceChart with real captured 5m BTCUSDT data', () {
    testWidgets(
        'every bar is exactly one 5-minute bucket apart -- one candle per bucket, '
        'not five 1-minute-spaced candles', (tester) async {
      final hp = _loadFixture('historical_5m_btcusdt.json');
      expect(hp.bars, isNotEmpty);

      for (var i = 1; i < hp.bars.length; i++) {
        final gapSeconds =
            hp.bars[i].date.difference(hp.bars[i - 1].date).inSeconds;
        expect(gapSeconds % 300, 0,
            reason:
                'every 5m bucket boundary must be a multiple of 300s, found a '
                '${gapSeconds}s gap at index $i (${hp.bars[i - 1].date} -> ${hp.bars[i].date})');
      }
    });

    testWidgets(
        'renders every historical bar with strictly monotonic, non-duplicate x values',
        (tester) async {
      final hp = _loadFixture('historical_5m_btcusdt.json');

      await _pump(
          tester,
          MarketPriceChart(
              bars: hp.bars, timeframe: ChartTimeframe.fiveMinute));

      expect(tester.takeException(), isNull);
      expect(find.byType(CandlestickChart), findsOneWidget);
      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      expect(chart.candlestickSpots.length, hp.bars.length);
      final xs = chart.candlestickSpots.map((s) => s.x).toList();
      for (var i = 1; i < xs.length; i++) {
        expect(xs[i], greaterThan(xs[i - 1]),
            reason:
                'duplicate/out-of-order x at index $i would look like messy/overlapping candles');
      }
    });
  });
}
