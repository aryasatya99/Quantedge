// Widget tests: TradeTable
//
// Memverifikasi rendering baris trade, empty state, dan pemetaan field
// backend (entry_index/exit_index/direction/return_pct/holding_periods/
// is_open_at_end) -- tanpa jaringan sungguhan.

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/core/models/trade.dart';
import 'package:quantedge_app/core/widgets/trade_table.dart';

Future<void> _pump(WidgetTester tester, Widget child) async {
  await tester.pumpWidget(MaterialApp(home: Scaffold(body: child)));
}

void main() {
  group('TradeTable', () {
    testWidgets('empty state shows a message, not an empty table',
        (tester) async {
      await _pump(tester, const TradeTable(trades: []));

      expect(
          find.text('No trades were generated for this run.'), findsOneWidget);
      expect(find.byKey(const Key('tradeDataTable')), findsNothing);
    });

    testWidgets('renders trade rows with backend fields mapped correctly',
        (tester) async {
      const trades = [
        Trade(
          entryIndex: 5,
          exitIndex: 10,
          direction: 'long',
          returnPct: 0.032,
          holdingPeriods: 5,
          isOpenAtEnd: false,
          entryDate: '2026-01-05',
          exitDate: '2026-01-10',
        ),
        Trade(
          entryIndex: 12,
          exitIndex: 15,
          direction: 'short',
          returnPct: -0.011,
          holdingPeriods: 3,
          isOpenAtEnd: true,
          entryDate: null,
          exitDate: null,
        ),
      ];

      await _pump(tester, const TradeTable(trades: trades));

      expect(find.byKey(const Key('tradeDataTable')), findsOneWidget);
      expect(find.text('2026-01-05'), findsOneWidget);
      expect(find.text('2026-01-10'), findsOneWidget);
      expect(find.text('#12'), findsOneWidget);
      expect(find.text('long'), findsOneWidget);
      expect(find.text('short'), findsOneWidget);
      expect(find.text('Closed'), findsOneWidget);
      expect(find.text('Open'), findsOneWidget);
    });

    testWidgets('renders stats summary when provided', (tester) async {
      const trades = [
        Trade(
          entryIndex: 0,
          exitIndex: 1,
          direction: 'long',
          returnPct: 0.01,
          holdingPeriods: 1,
          isOpenAtEnd: false,
          entryDate: null,
          exitDate: null,
        ),
      ];
      const stats = TradeStats(
        totalTrades: 1,
        winningTrades: 1,
        losingTrades: 0,
        tradeWinRate: 1.0,
        profitFactor: null,
        expectancy: 0.01,
        averageWin: 0.01,
        averageLoss: null,
        largestWin: 0.01,
        largestLoss: null,
        winningStreak: 1,
        losingStreak: 0,
      );

      await _pump(tester, const TradeTable(trades: trades, stats: stats));

      expect(find.textContaining('Total Trades'), findsOneWidget);
      expect(find.textContaining('Win Rate'), findsOneWidget);
    });

    testWidgets('renders average/largest win-loss and streak stats',
        (tester) async {
      const trades = [
        Trade(
          entryIndex: 0,
          exitIndex: 1,
          direction: 'long',
          returnPct: 0.06,
          holdingPeriods: 1,
          isOpenAtEnd: false,
          entryDate: null,
          exitDate: null,
        ),
        Trade(
          entryIndex: 2,
          exitIndex: 3,
          direction: 'long',
          returnPct: -0.04,
          holdingPeriods: 1,
          isOpenAtEnd: false,
          entryDate: null,
          exitDate: null,
        ),
      ];
      const stats = TradeStats(
        totalTrades: 2,
        winningTrades: 1,
        losingTrades: 1,
        tradeWinRate: 0.5,
        profitFactor: 1.5,
        expectancy: 0.01,
        averageWin: 0.06,
        averageLoss: -0.04,
        largestWin: 0.06,
        largestLoss: -0.04,
        winningStreak: 1,
        losingStreak: 1,
      );

      await _pump(tester, const TradeTable(trades: trades, stats: stats));

      expect(find.text('Average Win'), findsOneWidget);
      expect(find.text('Average Loss'), findsOneWidget);
      expect(find.text('Largest Win'), findsOneWidget);
      expect(find.text('Largest Loss'), findsOneWidget);
      expect(find.text('Winning Streak'), findsOneWidget);
      expect(find.text('Losing Streak'), findsOneWidget);
      expect(find.textContaining('6.00%'),
          findsWidgets); // averageWin & largestWin
      expect(find.textContaining('-4.00%'),
          findsWidgets); // averageLoss & largestLoss
    });
  });
}
