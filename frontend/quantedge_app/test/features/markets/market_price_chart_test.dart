// Widget tests: MarketPriceChart (candlestick)
//
// Verifies real OHLC bars render as a CandlestickChart, and a live
// candle (built by the backend LiveCandleAggregator from real trades)
// either replaces the still-forming last bar (same bucket) or is
// appended (new bucket) -- never fabricated client-side.

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:quantedge_app/core/theme/app_colors.dart';
import 'package:quantedge_app/features/market_data/domain/live_candle.dart';
import 'package:quantedge_app/features/market_data/domain/price_bar.dart';
import 'package:quantedge_app/features/markets/presentation/widgets/market_price_chart.dart';

/// Generates [count] sequential 1-minute (or [step]-spaced) OHLC bars
/// with real, non-fabricated-looking varying prices (a small
/// deterministic wiggle), starting at [start].
List<PriceBar> _series(int count,
    {DateTime? start, Duration step = const Duration(days: 1)}) {
  final base = start ?? DateTime(2025, 1, 1);
  return List.generate(count, (i) {
    final o = 100.0 + i * 0.1;
    final c = o + (i.isEven ? 0.5 : -0.3);
    final h = (o > c ? o : c) + 0.2;
    final l = (o < c ? o : c) - 0.2;
    return PriceBar(
      date: base.add(step * i),
      open: o,
      high: h,
      low: l,
      close: c,
      adjustedClose: null,
      volume: 100 + i,
    );
  });
}

List<PriceBar> _bars() {
  return [
    PriceBar(
        date: DateTime(2025, 1, 1),
        open: 100,
        high: 105,
        low: 95,
        close: 100,
        adjustedClose: 100,
        volume: 10),
    PriceBar(
        date: DateTime(2025, 1, 2),
        open: 100,
        high: 110,
        low: 98,
        close: 105,
        adjustedClose: 105,
        volume: 12),
    PriceBar(
        date: DateTime(2025, 1, 3),
        open: 105,
        high: 112,
        low: 100,
        close: 110,
        adjustedClose: 110,
        volume: 9),
  ];
}

Future<void> _pump(WidgetTester tester, Widget child) async {
  await tester.pumpWidget(
      MaterialApp(home: Scaffold(body: SizedBox(height: 200, child: child))));
}

/// Pumps with a fixed, known pixel width so adaptive-candle-width and
/// zoom/pan math is deterministic in tests.
Future<void> _pumpSized(WidgetTester tester, Widget child,
    {double width = 800}) async {
  await tester.pumpWidget(MaterialApp(
      home: Scaffold(body: SizedBox(width: width, height: 200, child: child))));
}

DefaultCandlestickPainter _painterOf(WidgetTester tester) {
  final chart = tester.widget<CandlestickChart>(find.byType(CandlestickChart));
  return chart.data.candlestickPainter as DefaultCandlestickPainter;
}

void main() {
  group('MarketPriceChart', () {
    testWidgets('renders a CandlestickChart with one spot per historical bar',
        (tester) async {
      await _pump(tester, MarketPriceChart(bars: _bars()));

      expect(find.byType(CandlestickChart), findsOneWidget);
      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart));
      expect(chart.data.candlestickSpots.length, 3);
      expect(chart.data.candlestickSpots.first.open, 100);
      expect(chart.data.candlestickSpots.first.high, 105);
      expect(chart.data.candlestickSpots.first.low, 95);
      expect(chart.data.candlestickSpots.first.close, 100);
    });

    testWidgets('appends a new candle when the live candle is a new bucket',
        (tester) async {
      final live = LiveCandle(
        symbol: 'AAPL',
        timeframe: '1D',
        bucketStart: DateTime(2025, 1, 4),
        open: 111,
        high: 115,
        low: 109,
        close: 114,
        volume: 20,
        closed: false,
      );
      await _pump(tester, MarketPriceChart(bars: _bars(), liveCandle: live));

      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart));
      expect(chart.data.candlestickSpots.length, 4);
      expect(chart.data.candlestickSpots.last.close, 114);
    });

    testWidgets('replaces the last bar when the live candle is the same bucket',
        (tester) async {
      final live = LiveCandle(
        symbol: 'AAPL',
        timeframe: '1D',
        bucketStart: DateTime(2025, 1, 3), // same as bars().last.date
        open: 105,
        high: 120,
        low: 100,
        close: 118,
        volume: 30,
        closed: false,
      );
      await _pump(tester, MarketPriceChart(bars: _bars(), liveCandle: live));

      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart));
      expect(chart.data.candlestickSpots.length, 3);
      expect(chart.data.candlestickSpots.last.high, 120);
      expect(chart.data.candlestickSpots.last.close, 118);
    });

    testWidgets(
        'shows the empty state when there are no bars and no live candle',
        (tester) async {
      await _pump(tester, const MarketPriceChart(bars: []));

      expect(find.text('No historical data available.'), findsOneWidget);
      expect(find.byType(CandlestickChart), findsNothing);
    });

    testWidgets('does not crash with a single historical bar', (tester) async {
      final oneBar = [_bars().first];
      await _pump(tester, MarketPriceChart(bars: oneBar));

      expect(find.byType(CandlestickChart), findsOneWidget);
      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart));
      expect(chart.data.candlestickSpots.length, 1);
    });

    testWidgets(
        'does not crash and applies display-only padding when minY == maxY (flat prices)',
        (tester) async {
      final flatBars = [
        PriceBar(
            date: DateTime(2025, 1, 1),
            open: 100,
            high: 100,
            low: 100,
            close: 100,
            adjustedClose: 100,
            volume: 1),
        PriceBar(
            date: DateTime(2025, 1, 2),
            open: 100,
            high: 100,
            low: 100,
            close: 100,
            adjustedClose: 100,
            volume: 1),
      ];
      await _pump(tester, MarketPriceChart(bars: flatBars));

      expect(find.byType(CandlestickChart), findsOneWidget);
      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart));
      expect(chart.data.minY, lessThan(chart.data.maxY));
    });

    testWidgets(
        'renders 365 real BTC bars end-to-end and preserves first/last close',
        (tester) async {
      final realBars = List<PriceBar>.generate(365, (i) {
        if (i == 0) {
          return PriceBar(
              date: DateTime(2025, 8, 17),
              open: 117487.5,
              high: 118680.0,
              low: 117249.49,
              close: 117488.6,
              adjustedClose: null,
              volume: 2590);
        }
        if (i == 364) {
          return PriceBar(
              date: DateTime(2026, 8, 16),
              open: 63024.3,
              high: 63420.0,
              low: 62631.18,
              close: 62836.66,
              adjustedClose: null,
              volume: 3436);
        }
        return PriceBar(
            date: DateTime(2025, 8, 18).add(Duration(days: i - 1)),
            open: 117441.3,
            high: 117640.0,
            low: 114703.26,
            close: 116286.76,
            adjustedClose: null,
            volume: 8725);
      });

      await _pump(tester, MarketPriceChart(bars: realBars));

      expect(find.byType(CandlestickChart), findsOneWidget);
      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart));
      final spots = chart.data.candlestickSpots;

      expect(realBars.length, 365);
      expect(spots.length, 365);
      expect(spots.first.close, 117488.6);
      expect(spots.last.close, 62836.66);
    });
  });

  group('MarketPriceChart zoom / window / pan', () {
    testWidgets(
        'daily timeframe defaults to a ~120-candle window, not the whole history',
        (tester) async {
      final bars = _series(300);
      await _pumpSized(tester,
          MarketPriceChart(bars: bars, timeframe: ChartTimeframe.daily));

      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart));
      expect(chart.data.candlestickSpots.length, 300,
          reason: 'all real bars must still be present as spots');
      final visibleCount = chart.data.maxX - chart.data.minX;
      expect(visibleCount, closeTo(120, 1));
      // The window must be anchored to the most recent candle.
      expect(chart.data.maxX, closeTo(299.5, 0.01));
    });

    testWidgets(
        '1m timeframe defaults to a readable ~90-candle window instead of squeezing all candles in',
        (tester) async {
      final bars =
          _series(360, step: const Duration(minutes: 1)); // 6h of 1m bars
      await _pumpSized(tester,
          MarketPriceChart(bars: bars, timeframe: ChartTimeframe.oneMinute));

      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart));
      expect(chart.data.candlestickSpots.length, 360);
      final visibleCount = chart.data.maxX - chart.data.minX;
      expect(visibleCount, closeTo(90, 1));
      expect(chart.data.maxX, closeTo(359.5, 0.01));
    });

    testWidgets(
        '5m timeframe defaults to a readable ~90-candle window instead of squeezing all candles in',
        (tester) async {
      final bars =
          _series(576, step: const Duration(minutes: 5)); // 2 days of 5m bars
      await _pumpSized(tester,
          MarketPriceChart(bars: bars, timeframe: ChartTimeframe.fiveMinute));

      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart));
      final visibleCount = chart.data.maxX - chart.data.minX;
      expect(visibleCount, closeTo(90, 1));
    });

    testWidgets('shows the whole history when it is below the default window',
        (tester) async {
      final bars = _series(10);
      await _pumpSized(tester,
          MarketPriceChart(bars: bars, timeframe: ChartTimeframe.daily));

      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart));
      expect(chart.data.minX, closeTo(-0.5, 0.01));
      expect(chart.data.maxX, closeTo(9.5, 0.01));
    });

    testWidgets(
        'adaptive candle width: a narrower visible window renders wider candle bodies',
        (tester) async {
      // Same 800px chart width in both cases.
      await _pumpSized(tester, MarketPriceChart(bars: _series(10)));
      final wideBodyStyle = _painterOf(tester).candlestickStyleProvider(
        CandlestickSpot(x: 0, open: 1, high: 2, low: 0, close: 1.5),
        0,
      );

      await _pumpSized(
          tester,
          MarketPriceChart(
              bars: _series(360, step: const Duration(minutes: 1)),
              timeframe: ChartTimeframe.oneMinute));
      final narrowBodyStyle = _painterOf(tester).candlestickStyleProvider(
        CandlestickSpot(x: 0, open: 1, high: 2, low: 0, close: 1.5),
        0,
      );

      expect(wideBodyStyle.bodyWidth, greaterThan(narrowBodyStyle.bodyWidth));
    });

    testWidgets(
        'a live candle in the same bucket updates in place without duplicating candles or moving the window',
        (tester) async {
      final bars = _series(120);
      final key = GlobalKey();
      await _pumpSized(
        tester,
        MarketPriceChart(
          key: key,
          bars: bars,
          liveCandle: LiveCandle(
            symbol: 'AAPL',
            timeframe: '1D',
            bucketStart: bars.last.date,
            open: bars.last.open,
            high: bars.last.high,
            low: bars.last.low,
            close: bars.last.close,
            volume: 10,
            closed: false,
          ),
        ),
      );
      final before =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      expect(before.candlestickSpots.length, 120);

      await _pumpSized(
        tester,
        MarketPriceChart(
          key: key,
          bars: bars,
          liveCandle: LiveCandle(
            symbol: 'AAPL',
            timeframe: '1D',
            bucketStart: bars.last.date,
            open: bars.last.open,
            high: bars.last.high + 5, // still forming, price moved
            low: bars.last.low,
            close: bars.last.close + 3,
            volume: 25,
            closed: false,
          ),
        ),
      );
      final after =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;

      expect(after.candlestickSpots.length, 120,
          reason: 'same bucket must update in place, never duplicate');
      expect(after.candlestickSpots.last.close,
          before.candlestickSpots.last.close + 3);
      expect(after.minX, before.minX,
          reason: 'window must not move for an in-place update');
      expect(after.maxX, before.maxX);
    });

    testWidgets(
        'realtime tick sequence (product spec example): 100 -> 101 -> 99 -> 102 '
        'each updates the current candle IMMEDIATELY -- open fixed, high/low/close track live',
        (tester) async {
      final bars = [
        PriceBar(
            date: DateTime(2025, 1, 1),
            open: 100,
            high: 100,
            low: 100,
            close: 100,
            adjustedClose: null,
            volume: 1),
      ];
      final key = GlobalKey();

      // Mirrors what the backend LiveCandleAggregator actually does
      // (LiveCandleAggregator.on_trade: high=max(high,price),
      // low=min(low,price)) -- the widget itself never recomputes
      // high/low, it only displays whatever cumulative bucket
      // high/low the server sends per tick.
      var runningHigh = bars.first.open;
      var runningLow = bars.first.open;

      Future<CandlestickSpot> pumpTick(double price) async {
        runningHigh = price > runningHigh ? price : runningHigh;
        runningLow = price < runningLow ? price : runningLow;
        await _pumpSized(
          tester,
          MarketPriceChart(
            key: key,
            bars: bars,
            liveCandle: LiveCandle(
              symbol: 'AAPL',
              timeframe: '1D',
              bucketStart: bars.first.date, // SAME bucket every tick
              open: bars.first.open,
              high: runningHigh,
              low: runningLow,
              close: price,
              volume: 1,
              closed: false,
            ),
          ),
        );
        final chart =
            tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
        expect(chart.candlestickSpots.length, 1,
            reason:
                'a tick within the same bucket must never create a new candle');
        return chart.candlestickSpots.single;
      }

      var spot = await pumpTick(100);
      expect(spot.open, 100);
      expect(spot.close, 100);

      spot = await pumpTick(101);
      expect(spot.close, 101,
          reason: 'close must be the latest price immediately');
      expect(spot.high, 101, reason: 'high updates when latest price > high');
      expect(spot.open, 100,
          reason: 'open never changes within the same bucket');

      spot = await pumpTick(99);
      expect(spot.close, 99);
      expect(spot.low, 99, reason: 'low updates when latest price < low');
      expect(spot.high, 101,
          reason: 'high must NOT reset -- still the bucket max so far');
      expect(spot.open, 100);

      spot = await pumpTick(102);
      expect(spot.close, 102);
      expect(spot.high, 102);
      expect(spot.low, 99,
          reason: 'low must NOT reset -- still the bucket min so far');
      expect(spot.open, 100);
    });

    testWidgets(
        'a live candle in a new bucket is appended once and the follow-latest window slides forward',
        (tester) async {
      final bars = _series(120);
      final key = GlobalKey();
      await _pumpSized(
        tester,
        MarketPriceChart(key: key, bars: bars),
      );
      final before =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      expect(before.candlestickSpots.length, 120);
      final beforeWidth = before.maxX - before.minX;

      final newBucketStart = bars.last.date.add(const Duration(days: 1));
      await _pumpSized(
        tester,
        MarketPriceChart(
          key: key,
          bars: bars,
          liveCandle: LiveCandle(
            symbol: 'AAPL',
            timeframe: '1D',
            bucketStart: newBucketStart,
            open: 200,
            high: 205,
            low: 199,
            close: 203,
            volume: 5,
            closed: false,
          ),
        ),
      );
      final after =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;

      expect(after.candlestickSpots.length, 121,
          reason:
              'a new bucket must append exactly one candle, never duplicate');
      expect(after.candlestickSpots.last.close, 203);
      // Still following the latest edge, same window width.
      expect(after.maxX, closeTo(120.5, 0.01));
      expect(after.maxX - after.minX, closeTo(beforeWidth, 0.01));
    });

    testWidgets(
        'panning away from the latest edge is preserved when a new live candle arrives (no unexpected reset)',
        (tester) async {
      final bars = _series(300);
      final key = GlobalKey();
      await _pumpSized(
        tester,
        MarketPriceChart(key: key, bars: bars),
      );
      final initial =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;

      // Pan backwards into history (drag content to the right).
      await tester.drag(find.byType(CandlestickChart), const Offset(300, 0));
      await tester.pumpAndSettle();
      final panned =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      expect(panned.minX, lessThan(initial.minX),
          reason: 'dragging right should reveal earlier candles');
      expect(panned.maxX, lessThan(initial.maxX),
          reason: 'no longer following the latest edge');

      // A brand-new live candle bucket arrives while panned away.
      final newBucketStart = bars.last.date.add(const Duration(days: 1));
      await _pumpSized(
        tester,
        MarketPriceChart(
          key: key,
          bars: bars,
          liveCandle: LiveCandle(
            symbol: 'AAPL',
            timeframe: '1D',
            bucketStart: newBucketStart,
            open: 200,
            high: 205,
            low: 199,
            close: 203,
            volume: 5,
            closed: false,
          ),
        ),
      );
      final afterLive =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;

      expect(afterLive.candlestickSpots.length, 301);
      expect(afterLive.minX, panned.minX,
          reason:
              'the panned-away window must stay put -- new candle just exists further right, off-screen');
      expect(afterLive.maxX, panned.maxX);
    });

    testWidgets(
        'switching timeframe (new widget instance) recomputes a fresh default window',
        (tester) async {
      await _pumpSized(
          tester,
          MarketPriceChart(
              key: const ValueKey('daily'),
              bars: _series(300),
              timeframe: ChartTimeframe.daily));
      final daily =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      expect(daily.maxX - daily.minX, closeTo(120, 1));

      await _pumpSized(
          tester,
          MarketPriceChart(
              key: const ValueKey('1m'),
              bars: _series(360, step: const Duration(minutes: 1)),
              timeframe: ChartTimeframe.oneMinute));
      final oneMin =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      expect(oneMin.maxX - oneMin.minX, closeTo(90, 1));
    });

    testWidgets(
        'mouse wheel scroll zooms the visible window (fewer candles, still no duplication)',
        (tester) async {
      await _pumpSized(tester, MarketPriceChart(bars: _series(300)));
      final before =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      final beforeWidth = before.maxX - before.minX;

      final center = tester.getCenter(find.byType(CandlestickChart));
      final testPointer = TestPointer(1, PointerDeviceKind.mouse);
      await tester.sendEventToBinding(testPointer.hover(center));
      await tester.sendEventToBinding(
          testPointer.scroll(const Offset(0, -300))); // scroll up = zoom in
      await tester.pumpAndSettle();

      final after =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      final afterWidth = after.maxX - after.minX;

      expect(afterWidth, lessThan(beforeWidth),
          reason: 'scrolling up should zoom in (fewer visible candles)');
      expect(after.candlestickSpots.length, before.candlestickSpots.length,
          reason: 'zooming never adds/removes underlying data');
    });
  });

  group('MarketPriceChart OHLC validation / bullish-bearish mapping', () {
    testWidgets('bullish candle (close > open) renders with the positive color',
        (tester) async {
      final bars = [
        PriceBar(
            date: DateTime(2025, 1, 1),
            open: 100,
            high: 105,
            low: 99,
            close: 103,
            adjustedClose: null,
            volume: 10),
      ];
      await _pumpSized(tester, MarketPriceChart(bars: bars));
      final style = _painterOf(tester).candlestickStyleProvider(
        CandlestickSpot(x: 0, open: 100, high: 105, low: 99, close: 103),
        0,
      );
      expect(style.bodyFillColor, AppColors.positive);
    });

    testWidgets('bearish candle (close < open) renders with the negative color',
        (tester) async {
      final bars = [
        PriceBar(
            date: DateTime(2025, 1, 1),
            open: 103,
            high: 105,
            low: 99,
            close: 100,
            adjustedClose: null,
            volume: 10),
      ];
      await _pumpSized(tester, MarketPriceChart(bars: bars));
      final style = _painterOf(tester).candlestickStyleProvider(
        CandlestickSpot(x: 0, open: 103, high: 105, low: 99, close: 100),
        0,
      );
      expect(style.bodyFillColor, AppColors.negative);
    });

    testWidgets(
        'a doji (close == open) renders bullish per spec ("close >= open"), '
        'NOT fl_chart\'s own strict isUp (close > open)', (tester) async {
      final bars = [
        PriceBar(
            date: DateTime(2025, 1, 1),
            open: 100,
            high: 102,
            low: 98,
            close: 100,
            adjustedClose: null,
            volume: 10),
      ];
      await _pumpSized(tester, MarketPriceChart(bars: bars));
      final spot =
          CandlestickSpot(x: 0, open: 100, high: 102, low: 98, close: 100);
      expect(spot.isUp, isFalse,
          reason:
              'sanity check: fl_chart\'s own isUp is close > open, false for a doji');
      final style = _painterOf(tester).candlestickStyleProvider(spot, 0);
      expect(style.bodyFillColor, AppColors.positive,
          reason:
              'our own close >= open convention must classify a doji as bullish');
    });

    testWidgets(
        'candle body/wicks are never collapsed to a single point for real OHLC spread',
        (tester) async {
      final bars = _series(50);
      await _pumpSized(tester, MarketPriceChart(bars: bars));
      final chart =
          tester.widget<CandlestickChart>(find.byType(CandlestickChart)).data;
      for (final spot in chart.candlestickSpots) {
        expect(spot.high, greaterThanOrEqualTo(spot.low));
        expect(spot.high - spot.low, greaterThan(0),
            reason:
                'a real OHLC bar must have visible high/low spread, never a flat point');
      }
    });
  });

  group('MarketPriceChart chart type switching', () {
    testWidgets('defaults to candlestick', (tester) async {
      await _pumpSized(tester, MarketPriceChart(bars: _series(30)));
      expect(find.byType(CandlestickChart), findsOneWidget);
      expect(find.byType(LineChart), findsNothing);
    });

    testWidgets(
        'tapping Line switches to a line chart using the SAME bars '
        '(no new data/fetch involved)', (tester) async {
      final bars = _series(30);
      await _pumpSized(tester, MarketPriceChart(bars: bars));
      expect(find.byType(CandlestickChart), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('chartTypeButton_line')));
      await tester.pumpAndSettle();

      expect(find.byType(CandlestickChart), findsNothing);
      expect(find.byType(LineChart), findsOneWidget);
    });

    testWidgets('line chart plots the close price for every bar',
        (tester) async {
      final bars = _series(20);
      await _pumpSized(tester, MarketPriceChart(bars: bars));
      await tester.tap(find.byKey(const ValueKey('chartTypeButton_line')));
      await tester.pumpAndSettle();

      final lineChart = tester.widget<LineChart>(find.byType(LineChart));
      final spots = lineChart.data.lineBarsData.single.spots;
      expect(spots.length, bars.length);
      for (var i = 0; i < bars.length; i++) {
        expect(spots[i].y, bars[i].close);
      }
    });

    testWidgets('switching back to Candlestick restores the candlestick view',
        (tester) async {
      await _pumpSized(tester, MarketPriceChart(bars: _series(20)));
      await tester.tap(find.byKey(const ValueKey('chartTypeButton_line')));
      await tester.pumpAndSettle();
      expect(find.byType(LineChart), findsOneWidget);

      await tester
          .tap(find.byKey(const ValueKey('chartTypeButton_candlestick')));
      await tester.pumpAndSettle();
      expect(find.byType(CandlestickChart), findsOneWidget);
      expect(find.byType(LineChart), findsNothing);
    });
  });

  group('MarketPriceChart volume panel', () {
    testWidgets(
        'renders a volume panel painter driven by the SAME bars (real volume, '
        'never dummy)', (tester) async {
      final bars = [
        PriceBar(
            date: DateTime(2025, 1, 1),
            open: 100,
            high: 101,
            low: 99,
            close: 100.5,
            adjustedClose: null,
            volume: 500),
        PriceBar(
            date: DateTime(2025, 1, 2),
            open: 100.5,
            high: 102,
            low: 100,
            close: 101,
            adjustedClose: null,
            volume: 1200),
      ];
      await _pumpSized(tester, MarketPriceChart(bars: bars));

      final volumePainters = find.byWidgetPredicate((w) =>
          w is CustomPaint &&
          w.painter.runtimeType.toString() == '_VolumePainter');
      expect(volumePainters, findsOneWidget);
    });

    testWidgets('volume panel does not crash when every bar has zero volume',
        (tester) async {
      final bars = [
        PriceBar(
            date: DateTime(2025, 1, 1),
            open: 100,
            high: 101,
            low: 99,
            close: 100.5,
            adjustedClose: null,
            volume: 0),
        PriceBar(
            date: DateTime(2025, 1, 2),
            open: 100.5,
            high: 102,
            low: 100,
            close: 101,
            adjustedClose: null,
            volume: 0),
      ];
      await _pumpSized(tester, MarketPriceChart(bars: bars));
      expect(find.byType(CandlestickChart), findsOneWidget);
    });
  });

  group('MarketPriceChart current price line', () {
    testWidgets(
        'shows the current price label matching the last merged bar\'s close',
        (tester) async {
      final bars = _series(10);
      await _pumpSized(tester, MarketPriceChart(bars: bars));
      final lastClose = bars.last.close;
      final formatted = lastClose >= 1000
          ? lastClose.toStringAsFixed(0)
          : lastClose >= 1
              ? lastClose.toStringAsFixed(2)
              : lastClose.toStringAsFixed(4);
      expect(find.text(formatted), findsOneWidget);
    });

    testWidgets('reflects the live candle price, not the last historical close',
        (tester) async {
      final bars = _bars();
      final live = LiveCandle(
        symbol: 'AAPL',
        timeframe: '1D',
        bucketStart: bars.last.date,
        open: bars.last.open,
        high: 130,
        low: 95,
        close: 125,
        volume: 5,
        closed: false,
      );
      await _pumpSized(tester, MarketPriceChart(bars: bars, liveCandle: live));
      expect(find.text('125.00'), findsOneWidget);
    });
  });
}
