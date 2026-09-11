// Widget tests: StrategyBuilderPage
//
// Memverifikasi condition builder (add/remove/change indicator/change
// operator/change value), AND/OR selection, position sizing, strategy
// preview, save, dan backtest action -- menggunakan fake repository
// (tanpa jaringan sungguhan).

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/backtesting/data/backtesting_repository.dart';
import 'package:quantedge_app/features/backtesting/domain/backtest_result.dart';
import 'package:quantedge_app/features/backtesting/presentation/providers/backtesting_provider.dart';
import 'package:quantedge_app/features/strategy_builder/data/strategy_repository.dart';
import 'package:quantedge_app/features/strategy_builder/domain/strategy_definition.dart';
import 'package:quantedge_app/features/strategy_builder/presentation/pages/strategy_builder_page.dart';
import 'package:quantedge_app/features/strategy_builder/presentation/providers/strategy_provider.dart';

class _FakeStrategyRepository extends StrategyRepository {
  _FakeStrategyRepository({this.shouldThrowOnSave = false}) : super(Dio());

  final bool shouldThrowOnSave;
  String? lastSavedName;
  ConditionGroup? lastEntryRule;
  ConditionGroup? lastExitRule;
  PositionSizing? lastPositionSizing;
  int saveCallCount = 0;
  String? backtestedId;

  StrategyDefinition _toResult({
    required String name,
    required String description,
    required String? symbol,
    required String? timeframe,
    required ConditionGroup entryRule,
    required ConditionGroup exitRule,
    required PositionSizing positionSizing,
    String id = 'saved-id',
  }) {
    return StrategyDefinition(
      id: id,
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
  Future<StrategyDefinition> createStrategy({
    required String name,
    required String description,
    required String? symbol,
    required String? timeframe,
    required ConditionGroup entryRule,
    required ConditionGroup exitRule,
    required PositionSizing positionSizing,
  }) async {
    saveCallCount++;
    if (shouldThrowOnSave) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'save failed');
    }
    lastSavedName = name;
    lastEntryRule = entryRule;
    lastExitRule = exitRule;
    lastPositionSizing = positionSizing;
    return _toResult(
      name: name,
      description: description,
      symbol: symbol,
      timeframe: timeframe,
      entryRule: entryRule,
      exitRule: exitRule,
      positionSizing: positionSizing,
    );
  }

  @override
  Future<StrategyDefinition> updateStrategy({
    required String id,
    required String name,
    required String description,
    required String? symbol,
    required String? timeframe,
    required ConditionGroup entryRule,
    required ConditionGroup exitRule,
    required PositionSizing positionSizing,
  }) async {
    saveCallCount++;
    lastSavedName = name;
    lastEntryRule = entryRule;
    lastExitRule = exitRule;
    lastPositionSizing = positionSizing;
    return _toResult(
      id: id,
      name: name,
      description: description,
      symbol: symbol,
      timeframe: timeframe,
      entryRule: entryRule,
      exitRule: exitRule,
      positionSizing: positionSizing,
    );
  }

  @override
  Future<BacktestResult> backtestStrategy({
    required String id,
    required List<double> prices,
    required double initialCapital,
    double transactionCostPct = 0.0,
  }) async {
    backtestedId = id;
    return BacktestResult(
      totalReturn: 0.25,
      annualizedReturn: 0.2,
      annualizedVolatility: 0.1,
      sharpeRatio: 2.0,
      sortinoRatio: 2.5,
      calmarRatio: 4.0,
      maxDrawdown: 0.05,
      numTrades: 4,
      winRate: 0.75,
      equityCurve: List.generate(prices.length, (i) => 10000.0 + i * 2),
    );
  }
}

class _FakeBacktestingRepository extends BacktestingRepository {
  _FakeBacktestingRepository() : super(Dio());

  @override
  List<double> generateSyntheticPrices({
    int numDays = 250,
    double startPrice = 100,
    double annualDrift = 0.08,
    double annualVolatility = 0.2,
  }) {
    return List.generate(numDays, (i) => 100.0 + i * 0.1);
  }
}

Future<void> _pumpPage(
  WidgetTester tester,
  StrategyRepository strategyRepository, {
  StrategyDefinition? existingStrategy,
}) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        strategyRepositoryProvider.overrideWithValue(strategyRepository),
        backtestingRepositoryProvider
            .overrideWithValue(_FakeBacktestingRepository()),
      ],
      child: MaterialApp(
          home: StrategyBuilderPage(existingStrategy: existingStrategy)),
    ),
  );
}

void main() {
  group('StrategyBuilderPage', () {
    testWidgets('renders default entry/exit condition and preview',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      expect(find.text('Entry Conditions'), findsOneWidget);
      expect(find.text('Exit Conditions'), findsOneWidget);
      expect(find.text('Strategy Preview'), findsOneWidget);
      expect(find.byKey(const Key('strategyPreviewEntryText')), findsOneWidget);
    });

    testWidgets('add condition adds a new condition row', (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('entryCondition_1')), findsNothing);

      await tester
          .ensureVisible(find.byKey(const Key('entryAddConditionButton')));
      await tester.tap(find.byKey(const Key('entryAddConditionButton')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('entryCondition_1')), findsOneWidget);
    });

    testWidgets('remove condition removes the condition row', (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await tester
          .ensureVisible(find.byKey(const Key('entryAddConditionButton')));
      await tester.tap(find.byKey(const Key('entryAddConditionButton')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('entryCondition_1')), findsOneWidget);

      await tester.ensureVisible(
          find.byKey(const Key('conditionRemoveButton_entry_1')));
      await tester.tap(find.byKey(const Key('conditionRemoveButton_entry_1')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('entryCondition_1')), findsNothing);
    });

    testWidgets('changing operator updates the preview text', (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('conditionOperator_entry_0')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('<').last);
      await tester.pumpAndSettle();

      final preview = tester
          .widget<Text>(find.byKey(const Key('strategyPreviewEntryText')));
      expect(preview.data, contains('<'));
    });

    testWidgets('changing indicator type updates operand fields',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('conditionLeftIndicator_entry_0')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('RSI').last);
      await tester.pumpAndSettle();

      final preview = tester
          .widget<Text>(find.byKey(const Key('strategyPreviewEntryText')));
      expect(preview.data, contains('RSI'));
    });

    testWidgets('changing constant value updates preview', (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      // Ganti right operand entry condition ke Value (constant).
      await tester.tap(find.byKey(const Key('conditionRightType_entry_0')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Value').last);
      await tester.pumpAndSettle();

      await tester.enterText(
          find.byKey(const Key('conditionRightConstant_entry_0')), '42');
      await tester.pump();

      final preview = tester
          .widget<Text>(find.byKey(const Key('strategyPreviewEntryText')));
      expect(preview.data, contains('42'));
    });

    testWidgets('AND/OR selector toggles logical operator in preview',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await tester
          .ensureVisible(find.byKey(const Key('entryAddConditionButton')));
      await tester.tap(find.byKey(const Key('entryAddConditionButton')));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const Key('entryLogicalOperator')));
      await tester.tap(find.byKey(const Key('entryLogicalOperator')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OR').last);
      await tester.pumpAndSettle();

      final preview = tester
          .widget<Text>(find.byKey(const Key('strategyPreviewEntryText')));
      expect(preview.data, contains('OR'));
    });

    testWidgets('position sizing changes are reflected in preview',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      await tester.enterText(
          find.byKey(const Key('positionSizingValueField')), '25');
      await tester.pump();

      final preview = tester.widget<Text>(
          find.byKey(const Key('strategyPreviewPositionSizingText')));
      expect(preview.data, contains('25'));
    });

    testWidgets('save strategy calls repository and shows confirmation',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      await tester.enterText(
          find.byKey(const Key('strategyNameField')), 'My Strategy');
      await tester.ensureVisible(find.byKey(const Key('saveStrategyButton')));
      await tester.tap(find.byKey(const Key('saveStrategyButton')));
      await tester.pumpAndSettle();

      expect(repository.saveCallCount, 1);
      expect(repository.lastSavedName, 'My Strategy');
      expect(find.text('Strategy saved'), findsOneWidget);
    });

    testWidgets('save failure shows an error message', (tester) async {
      final repository = _FakeStrategyRepository(shouldThrowOnSave: true);

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      await tester.enterText(
          find.byKey(const Key('strategyNameField')), 'Broken');
      await tester.ensureVisible(find.byKey(const Key('saveStrategyButton')));
      await tester.tap(find.byKey(const Key('saveStrategyButton')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('strategyBuilderErrorText')), findsOneWidget);
    });

    testWidgets('loading strategy for edit pre-fills the form', (tester) async {
      final repository = _FakeStrategyRepository();
      final existing = StrategyDefinition(
        id: 'strat-42',
        name: 'Existing Strategy',
        description: 'desc',
        symbol: 'MSFT',
        timeframe: '1D',
        entryRule: const ConditionGroup(
          operator: LogicalOperator.and,
          conditions: [
            Condition(
              left: Operand(
                  type: OperandType.indicator,
                  indicator: IndicatorType.ema,
                  period: 12),
              operator: ComparisonOperator.greaterThan,
              right: Operand(type: OperandType.constant, constantValue: 5),
            ),
          ],
        ),
        exitRule: const ConditionGroup(
          operator: LogicalOperator.and,
          conditions: [
            Condition(
              left: Operand(
                  type: OperandType.indicator,
                  indicator: IndicatorType.ema,
                  period: 12),
              operator: ComparisonOperator.lessThan,
              right: Operand(type: OperandType.constant, constantValue: 5),
            ),
          ],
        ),
        positionSizing: const PositionSizing(
            type: PositionSizingType.fixedQuantity, value: 50),
        conditionCount: 2,
        createdAt: '2026-08-01T00:00:00Z',
        updatedAt: '2026-08-01T00:00:00Z',
      );

      await _pumpPage(tester, repository, existingStrategy: existing);
      await tester.pumpAndSettle();

      expect(find.text('Edit Strategy'), findsOneWidget);
      final nameField =
          tester.widget<TextField>(find.byKey(const Key('strategyNameField')));
      expect(nameField.controller?.text, 'Existing Strategy');
    });

    testWidgets('run backtest saves strategy then shows backtest results',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      await tester.enterText(
          find.byKey(const Key('strategyNameField')), 'Backtest Me');
      await tester.ensureVisible(find.byKey(const Key('runBacktestButton')));
      await tester.tap(find.byKey(const Key('runBacktestButton')));
      await tester.pumpAndSettle();

      expect(repository.backtestedId, isNotNull);
      expect(find.text('Equity Curve'), findsOneWidget);
      expect(find.textContaining('25.00%'), findsWidgets);
    });
  });
}
