// Widget tests: StrategyBuilderPage -- Historical Backtest section
//
// Memverifikasi symbol input, date selection, Run Backtest action,
// loading state, unavailable state, successful result (equity curve),
// dan error state -- menggunakan fake repository (tanpa jaringan
// sungguhan).

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/backtesting/domain/backtest_result.dart';
import 'package:quantedge_app/features/strategy_builder/data/strategy_repository.dart';
import 'package:quantedge_app/features/strategy_builder/domain/historical_backtest_result.dart';
import 'package:quantedge_app/features/strategy_builder/domain/strategy_definition.dart';
import 'package:quantedge_app/features/strategy_builder/presentation/pages/strategy_builder_page.dart';
import 'package:quantedge_app/features/strategy_builder/presentation/providers/strategy_provider.dart';

class _FakeStrategyRepository extends StrategyRepository {
  _FakeStrategyRepository({this.neverResolveHistorical = false}) : super(Dio());

  final bool neverResolveHistorical;
  HistoricalBacktestResult? historicalResultToReturn;
  bool shouldThrowOnHistorical = false;
  String? lastHistoricalSymbol;
  DateTime? lastHistoricalStart;
  DateTime? lastHistoricalEnd;
  int historicalCallCount = 0;

  @override
  Future<StrategyDefinition> createStrategy({
    required String name,
    required String description,
    required String? symbol,
    required String? timeframe,
    required ConditionGroup entryRule,
    required ConditionGroup exitRule,
    required PositionSizing positionSizing,
  }) async {
    return StrategyDefinition(
      id: 'saved-id',
      name: name,
      description: description,
      symbol: symbol,
      timeframe: timeframe,
      entryRule: entryRule,
      exitRule: exitRule,
      positionSizing: positionSizing,
      conditionCount: entryRule.conditions.length + exitRule.conditions.length,
      createdAt: '2026-08-01T00:00:00Z',
      updatedAt: '2026-08-01T00:00:00Z',
    );
  }

  @override
  Future<HistoricalBacktestResult> backtestStrategyFromHistoricalData({
    required String id,
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
  }) async {
    historicalCallCount++;
    lastHistoricalSymbol = symbol;
    lastHistoricalStart = startDate;
    lastHistoricalEnd = endDate;

    if (neverResolveHistorical) {
      return Completer<HistoricalBacktestResult>().future;
    }
    if (shouldThrowOnHistorical) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return historicalResultToReturn ??
        const HistoricalBacktestResult(
          status: BacktestAvailability.available,
          result: BacktestResult(
            totalReturn: 0.25,
            annualizedReturn: 0.2,
            annualizedVolatility: 0.1,
            sharpeRatio: 2.0,
            sortinoRatio: 2.5,
            calmarRatio: 4.0,
            maxDrawdown: 0.05,
            numTrades: 4,
            winRate: 0.75,
            equityCurve: [10000, 10500, 11000, 12500],
          ),
          reason: null,
          observationsUsed: 100,
        );
  }
}

Future<void> _pumpPage(
    WidgetTester tester, StrategyRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [strategyRepositoryProvider.overrideWithValue(repository)],
      child: const MaterialApp(home: StrategyBuilderPage()),
    ),
  );
}

Future<void> _fillHistoricalForm(WidgetTester tester) async {
  await tester.enterText(
      find.byKey(const Key('strategyNameField')), 'My Strategy');
  await tester.enterText(
      find.byKey(const Key('historicalSymbolField')), 'AAPL');
}

void main() {
  group('StrategyBuilderPage Historical Backtest', () {
    testWidgets('renders symbol input and date pickers', (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      expect(find.text('Historical Backtest'), findsOneWidget);
      expect(find.byKey(const Key('historicalSymbolField')), findsOneWidget);
      expect(
          find.byKey(const Key('historicalStartDateButton')), findsOneWidget);
      expect(find.byKey(const Key('historicalEndDateButton')), findsOneWidget);
    });

    testWidgets(
        'missing symbol/date shows an error instead of calling repository', (
      tester,
    ) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      await tester.enterText(
          find.byKey(const Key('strategyNameField')), 'My Strategy');
      await tester
          .ensureVisible(find.byKey(const Key('runHistoricalBacktestButton')));
      await tester.tap(find.byKey(const Key('runHistoricalBacktestButton')));
      await tester.pumpAndSettle();

      expect(repository.historicalCallCount, 0);
      expect(
          find.byKey(const Key('historicalBacktestErrorText')), findsOneWidget);
    });

    testWidgets('loading state shows a progress indicator on the button',
        (tester) async {
      final repository = _FakeStrategyRepository(neverResolveHistorical: true);

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _fillHistoricalForm(tester);

      await tester
          .ensureVisible(find.byKey(const Key('historicalStartDateButton')));
      await tester.tap(find.byKey(const Key('historicalStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester
          .ensureVisible(find.byKey(const Key('historicalEndDateButton')));
      await tester.tap(find.byKey(const Key('historicalEndDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester
          .ensureVisible(find.byKey(const Key('runHistoricalBacktestButton')));
      await tester.tap(find.byKey(const Key('runHistoricalBacktestButton')));
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsOneWidget);
      expect(repository.historicalCallCount, 1);
    });

    testWidgets(
        'successful historical backtest renders equity curve and completed message',
        (
      tester,
    ) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _fillHistoricalForm(tester);

      await tester
          .ensureVisible(find.byKey(const Key('historicalStartDateButton')));
      await tester.tap(find.byKey(const Key('historicalStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester
          .ensureVisible(find.byKey(const Key('historicalEndDateButton')));
      await tester.tap(find.byKey(const Key('historicalEndDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester
          .ensureVisible(find.byKey(const Key('runHistoricalBacktestButton')));
      await tester.tap(find.byKey(const Key('runHistoricalBacktestButton')));
      await tester.pumpAndSettle();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastHistoricalSymbol, 'AAPL');
      expect(find.byKey(const Key('historicalBacktestCompletedText')),
          findsOneWidget);
      expect(find.text('Equity Curve'), findsWidgets);
    });

    testWidgets(
        'unavailable status shows "Backtest unavailable" with reason, not fake numbers',
        (
      tester,
    ) async {
      final repository = _FakeStrategyRepository()
        ..historicalResultToReturn = const HistoricalBacktestResult(
          status: BacktestAvailability.unavailable,
          result: null,
          reason: 'No historical data provider is currently configured.',
          observationsUsed: 0,
        );

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _fillHistoricalForm(tester);

      await tester
          .ensureVisible(find.byKey(const Key('historicalStartDateButton')));
      await tester.tap(find.byKey(const Key('historicalStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester
          .ensureVisible(find.byKey(const Key('historicalEndDateButton')));
      await tester.tap(find.byKey(const Key('historicalEndDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester
          .ensureVisible(find.byKey(const Key('runHistoricalBacktestButton')));
      await tester.tap(find.byKey(const Key('runHistoricalBacktestButton')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('historicalBacktestUnavailableText')),
          findsOneWidget);
      expect(
        find.text('No historical data provider is currently configured.'),
        findsOneWidget,
      );
      expect(find.byKey(const Key('historicalBacktestCompletedText')),
          findsNothing);
    });

    testWidgets('repository error shows error message', (tester) async {
      final repository = _FakeStrategyRepository()
        ..shouldThrowOnHistorical = true;

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _fillHistoricalForm(tester);

      await tester
          .ensureVisible(find.byKey(const Key('historicalStartDateButton')));
      await tester.tap(find.byKey(const Key('historicalStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester
          .ensureVisible(find.byKey(const Key('historicalEndDateButton')));
      await tester.tap(find.byKey(const Key('historicalEndDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester
          .ensureVisible(find.byKey(const Key('runHistoricalBacktestButton')));
      await tester.tap(find.byKey(const Key('runHistoricalBacktestButton')));
      await tester.pumpAndSettle();

      expect(
          find.byKey(const Key('historicalBacktestErrorText')), findsOneWidget);
    });
  });
}
