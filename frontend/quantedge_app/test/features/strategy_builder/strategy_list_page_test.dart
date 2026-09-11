// Widget tests: StrategyListPage
//
// Memverifikasi state machine (initial/loading/success/empty/error),
// rendering strategy cards, refresh, dan delete -- menggunakan fake
// repository (tanpa jaringan sungguhan), mengikuti pola yang sama
// dengan test/features/news/news_page_test.dart.

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/backtesting/domain/backtest_result.dart';
import 'package:quantedge_app/features/strategy_builder/data/strategy_repository.dart';
import 'package:quantedge_app/features/strategy_builder/domain/strategy_definition.dart';
import 'package:quantedge_app/features/strategy_builder/presentation/pages/strategy_list_page.dart';
import 'package:quantedge_app/features/strategy_builder/presentation/providers/strategy_provider.dart';

class _FakeStrategyRepository extends StrategyRepository {
  _FakeStrategyRepository({
    this.strategies = const [],
    this.shouldThrowOnList = false,
    this.neverResolve = false,
  }) : super(Dio());

  List<StrategyDefinition> strategies;
  final bool shouldThrowOnList;
  final bool neverResolve;

  int listCallCount = 0;
  String? deletedId;

  @override
  Future<List<StrategyDefinition>> listStrategies() async {
    listCallCount++;
    if (neverResolve) {
      return Completer<List<StrategyDefinition>>().future;
    }
    if (shouldThrowOnList) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return strategies;
  }

  @override
  Future<void> deleteStrategy(String id) async {
    deletedId = id;
    strategies = strategies.where((s) => s.id != id).toList();
  }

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
    final created = StrategyDefinition(
      id: 'new-id',
      name: name,
      description: description,
      symbol: symbol,
      timeframe: timeframe,
      entryRule: entryRule,
      exitRule: exitRule,
      positionSizing: positionSizing,
      conditionCount: entryRule.conditions.length + exitRule.conditions.length,
      createdAt: DateTime.now().toIso8601String(),
      updatedAt: DateTime.now().toIso8601String(),
    );
    strategies = [...strategies, created];
    return created;
  }

  @override
  Future<BacktestResult> backtestStrategy({
    required String id,
    required List<double> prices,
    required double initialCapital,
    double transactionCostPct = 0.0,
  }) async {
    return BacktestResult(
      totalReturn: 0.1,
      annualizedReturn: 0.1,
      annualizedVolatility: 0.05,
      sharpeRatio: 1.5,
      sortinoRatio: 1.8,
      calmarRatio: 5.0,
      maxDrawdown: 0.02,
      numTrades: 3,
      winRate: 0.6,
      equityCurve: List.generate(prices.length, (i) => 10000.0 + i),
    );
  }
}

StrategyDefinition _sampleStrategy(
    {String id = 'strat-1', String name = 'Golden Cross'}) {
  return StrategyDefinition(
    id: id,
    name: name,
    description: 'Classic golden cross',
    symbol: 'AAPL',
    timeframe: '1D',
    entryRule: const ConditionGroup(
      operator: LogicalOperator.and,
      conditions: [
        Condition(
          left: Operand(
              type: OperandType.indicator,
              indicator: IndicatorType.sma,
              period: 20),
          operator: ComparisonOperator.greaterThan,
          right: Operand(
              type: OperandType.indicator,
              indicator: IndicatorType.sma,
              period: 50),
        ),
      ],
    ),
    exitRule: const ConditionGroup(
      operator: LogicalOperator.and,
      conditions: [
        Condition(
          left: Operand(
              type: OperandType.indicator,
              indicator: IndicatorType.sma,
              period: 20),
          operator: ComparisonOperator.lessThan,
          right: Operand(
              type: OperandType.indicator,
              indicator: IndicatorType.sma,
              period: 50),
        ),
      ],
    ),
    positionSizing: const PositionSizing(
        type: PositionSizingType.percentOfCapital, value: 10),
    conditionCount: 2,
    createdAt: '2026-08-01T00:00:00Z',
    updatedAt: '2026-08-01T00:00:00Z',
  );
}

Future<void> _pumpPage(
    WidgetTester tester, StrategyRepository repository) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [strategyRepositoryProvider.overrideWithValue(repository)],
      // StrategyListPage no longer renders its own Scaffold/AppBar/FAB
      // (redesign -- AppShell's topbar already shows the title, same as
      // Dashboard/Portfolio/Watchlist/Backtesting/Factor Model), so the
      // test provides a Scaffold directly.
      child: const MaterialApp(home: Scaffold(body: StrategyListPage())),
    ),
  );
}

void main() {
  group('StrategyListPage', () {
    testWidgets('loading state shows a progress indicator', (tester) async {
      final repository = _FakeStrategyRepository(neverResolve: true);

      await _pumpPage(tester, repository);
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsOneWidget);
    });

    testWidgets('successful state renders strategy cards', (tester) async {
      final repository =
          _FakeStrategyRepository(strategies: [_sampleStrategy()]);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('Golden Cross'), findsOneWidget);
      expect(find.textContaining('2 condition(s)'), findsOneWidget);
    });

    testWidgets('empty state shows create-strategy prompt, not an error',
        (tester) async {
      final repository = _FakeStrategyRepository(strategies: const []);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.textContaining('No strategies yet'), findsOneWidget);
      expect(find.text('Unable to load strategies.'), findsNothing);
    });

    testWidgets('error state shows retry button and retry re-fetches',
        (tester) async {
      final repository = _FakeStrategyRepository(shouldThrowOnList: true);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('Unable to load strategies.'), findsOneWidget);
      expect(find.widgetWithText(FilledButton, 'Retry'), findsOneWidget);

      final callCountBeforeRetry = repository.listCallCount;
      await tester.tap(find.widgetWithText(FilledButton, 'Retry'));
      await tester.pump();
      await tester.pump();

      expect(repository.listCallCount, callCountBeforeRetry + 1);
    });

    testWidgets('refresh button re-fetches strategies', (tester) async {
      final repository =
          _FakeStrategyRepository(strategies: [_sampleStrategy()]);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      final callCountBefore = repository.listCallCount;
      await tester.tap(find.byKey(const Key('strategyRefreshButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.listCallCount, callCountBefore + 1);
    });

    testWidgets('delete removes the strategy after confirmation',
        (tester) async {
      final repository =
          _FakeStrategyRepository(strategies: [_sampleStrategy()]);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      await tester.tap(find.byKey(const Key('strategyMenuButton_strat-1')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Delete').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Delete').last);
      await tester.pumpAndSettle();

      expect(repository.deletedId, 'strat-1');
      expect(find.text('Golden Cross'), findsNothing);
    });

    testWidgets('new strategy button navigates to the builder page',
        (tester) async {
      final repository = _FakeStrategyRepository(strategies: const []);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      await tester.tap(find.byKey(const Key('newStrategyButton')));
      await tester.pumpAndSettle();

      expect(find.text('New Strategy'), findsOneWidget);
    });
  });
}
