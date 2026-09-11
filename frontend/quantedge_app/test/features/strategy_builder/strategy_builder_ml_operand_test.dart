// Widget tests: ML Signal/ML Probability operand support in the
// existing Strategy Builder condition editor -- verifies the model
// picker (GET /ml/models) loading/empty/error/selected states, model
// selection persisting into StrategyDefinition, symbol-based
// filtering, ML Signal literal selection, and preview rendering,
// WITHOUT any new screen/navigation.

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/backtesting/data/backtesting_repository.dart';
import 'package:quantedge_app/features/backtesting/presentation/providers/backtesting_provider.dart';
import 'package:quantedge_app/features/strategy_builder/data/strategy_repository.dart';
import 'package:quantedge_app/features/strategy_builder/domain/ml_model_detail.dart';
import 'package:quantedge_app/features/strategy_builder/domain/ml_model_summary.dart';
import 'package:quantedge_app/features/strategy_builder/domain/strategy_definition.dart';
import 'package:quantedge_app/features/strategy_builder/presentation/pages/strategy_builder_page.dart';
import 'package:quantedge_app/features/strategy_builder/presentation/providers/strategy_provider.dart';

class _FakeStrategyRepository extends StrategyRepository {
  _FakeStrategyRepository() : super(Dio());

  List<MLModelSummary> modelsToReturn = const [
    MLModelSummary(
      symbol: 'AAPL',
      modelName: 'xgboost_signal_v1',
      modelVersion: '1.0',
      trainedAt: '2026-08-01T00:00:00Z',
    ),
  ];
  bool shouldThrowOnGetModels = false;
  bool neverResolveGetModels = false;
  String? lastRequestedSymbol;
  int getMlModelsCallCount = 0;

  MLModelDetail? detailToReturn;
  bool shouldThrowOnGetModelDetail = false;
  bool neverResolveGetModelDetail = false;
  int getMlModelDetailCallCount = 0;
  String? lastDetailSymbol;
  String? lastDetailModelName;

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
  Future<List<MLModelSummary>> getMlModels({String? symbol}) async {
    getMlModelsCallCount++;
    lastRequestedSymbol = symbol;
    if (neverResolveGetModels) {
      return Completer<List<MLModelSummary>>().future;
    }
    if (shouldThrowOnGetModels) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return modelsToReturn;
  }

  @override
  Future<MLModelDetail> getMlModelDetail({
    required String symbol,
    required String modelName,
  }) async {
    getMlModelDetailCallCount++;
    lastDetailSymbol = symbol;
    lastDetailModelName = modelName;
    if (neverResolveGetModelDetail) {
      return Completer<MLModelDetail>().future;
    }
    if (shouldThrowOnGetModelDetail) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return detailToReturn ??
        MLModelDetail(
          symbol: symbol,
          modelName: modelName,
          modelVersion: '1.0',
          trainedAt: '2026-08-01T00:00:00Z',
          accuracy: 0.61,
          precision: 0.59,
          recall: 0.63,
          f1: 0.61,
          rocAuc: 0.64,
          buyThreshold: 0.55,
          sellThreshold: 0.45,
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
    WidgetTester tester, _FakeStrategyRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        strategyRepositoryProvider.overrideWithValue(repository),
        backtestingRepositoryProvider
            .overrideWithValue(_FakeBacktestingRepository()),
      ],
      child: const MaterialApp(home: StrategyBuilderPage()),
    ),
  );
}

Future<void> _selectLeftOperandType(WidgetTester tester, String label) async {
  await tester.tap(find.byKey(const Key('conditionLeftType_entry_0')));
  await tester.pumpAndSettle();
  await tester.tap(find.text(label).last);
  await tester.pumpAndSettle();
}

Future<void> _selectLeftModel(WidgetTester tester, String modelName) async {
  await tester.tap(find.byKey(const Key('conditionLeftMlModelPicker_entry_0')));
  await tester.pumpAndSettle();
  await tester.tap(find.textContaining(modelName).last);
  await tester.pumpAndSettle();
}

void main() {
  group('Strategy Builder ML model picker', () {
    testWidgets('shows loading state while models are being fetched',
        (tester) async {
      final repository = _FakeStrategyRepository()
        ..neverResolveGetModels = true;

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pump();

      expect(find.byKey(const Key('conditionLeftMlModelsLoading_entry_0')),
          findsOneWidget);
      expect(find.text('Loading models...'), findsOneWidget);
    });

    testWidgets('renders the model picker with available models once loaded',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('conditionLeftMlModelPicker_entry_0')),
          findsOneWidget);
      expect(find.text('Default model'), findsOneWidget);

      await tester
          .tap(find.byKey(const Key('conditionLeftMlModelPicker_entry_0')));
      await tester.pumpAndSettle();

      expect(find.textContaining('xgboost_signal_v1'), findsOneWidget);
      expect(find.text('Default model'), findsWidgets);
    });

    testWidgets('shows empty state when no trained models are available',
        (tester) async {
      final repository = _FakeStrategyRepository()..modelsToReturn = const [];

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Prob');
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('conditionLeftMlModelsEmpty_entry_0')),
          findsOneWidget);
      expect(find.text('No trained ML models available. Train a model first.'),
          findsOneWidget);
    });

    testWidgets('shows error state with retry button when loading fails',
        (tester) async {
      final repository = _FakeStrategyRepository()
        ..shouldThrowOnGetModels = true;

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('conditionLeftMlModelsError_entry_0')),
          findsOneWidget);
      expect(find.text('Unable to load ML models.'), findsOneWidget);
      expect(find.byKey(const Key('conditionLeftMlModelsRetry_entry_0')),
          findsOneWidget);
    });

    testWidgets('retry button re-fetches the model list after a failure',
        (tester) async {
      final repository = _FakeStrategyRepository()
        ..shouldThrowOnGetModels = true;

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('conditionLeftMlModelsError_entry_0')),
          findsOneWidget);

      repository.shouldThrowOnGetModels = false;
      await tester
          .tap(find.byKey(const Key('conditionLeftMlModelsRetry_entry_0')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('conditionLeftMlModelPicker_entry_0')),
          findsOneWidget);
      expect(repository.getMlModelsCallCount, greaterThan(1));
    });

    testWidgets('selecting a model populates the operand and preview',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Prob');
      await tester.pumpAndSettle();

      await tester
          .tap(find.byKey(const Key('conditionLeftMlModelPicker_entry_0')));
      await tester.pumpAndSettle();
      await tester.tap(find.textContaining('xgboost_signal_v1').last);
      await tester.pumpAndSettle();

      final preview = tester
          .widget<Text>(find.byKey(const Key('strategyPreviewEntryText')));
      expect(preview.data, contains('xgboost_signal_v1'));
    });

    testWidgets(
        'leaving picker on "Default model" means no explicit model name',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();

      final preview = tester
          .widget<Text>(find.byKey(const Key('strategyPreviewEntryText')));
      expect(preview.data, contains('ML Signal'));
      expect(preview.data, isNot(contains('ML Signal (')));
    });

    testWidgets(
        'selecting ML Signal Value operand shows BUY/HOLD/SELL dropdown',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('conditionRightType_entry_0')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('ML Value').last);
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('conditionRightMlSignalLiteral_entry_0')),
          findsOneWidget);
      expect(find.text('BUY'), findsOneWidget);
    });

    testWidgets('ML Signal == BUY renders correctly in the preview',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('conditionRightType_entry_0')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('ML Value').last);
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('conditionOperator_entry_0')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('==').last);
      await tester.pumpAndSettle();

      final preview = tester
          .widget<Text>(find.byKey(const Key('strategyPreviewEntryText')));
      expect(preview.data, contains('ML Signal'));
      expect(preview.data, contains('=='));
      expect(preview.data, contains('BUY'));
    });

    testWidgets('changing the strategy symbol field refreshes the model filter',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      await tester.enterText(
          find.byKey(const Key('strategySymbolField')), 'AAPL');
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();

      expect(repository.lastRequestedSymbol, 'AAPL');
    });

    testWidgets('existing non-ML condition editor still works (regression)',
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

    testWidgets('all operand type options are present in the dropdown',
        (tester) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('conditionLeftType_entry_0')));
      await tester.pumpAndSettle();

      expect(find.text('Indicator').last, findsOneWidget);
      expect(find.text('Price').last, findsOneWidget);
      expect(find.text('Value').last, findsOneWidget);
      expect(find.text('ML Signal').last, findsOneWidget);
      expect(find.text('ML Prob').last, findsOneWidget);
      expect(find.text('ML Value').last, findsOneWidget);
    });
  });

  group('Strategy Builder ML model detail card', () {
    testWidgets('loads and renders correct metrics after selecting a model',
        (tester) async {
      final repository = _FakeStrategyRepository()
        ..detailToReturn = const MLModelDetail(
          symbol: 'AAPL',
          modelName: 'xgboost_signal_v1',
          modelVersion: '1.0',
          trainedAt: '2026-08-01T00:00:00Z',
          accuracy: 0.61,
          precision: 0.59,
          recall: 0.63,
          f1: 0.61,
          rocAuc: 0.64,
          buyThreshold: 0.55,
          sellThreshold: 0.45,
        );

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Prob');
      await tester.pumpAndSettle();
      await _selectLeftModel(tester, 'xgboost_signal_v1');
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('conditionLeftMlModelDetailContent_entry_0')),
          findsOneWidget);
      expect(find.text('xgboost_signal_v1'), findsWidgets);
      expect(find.text('61%'), findsWidgets); // accuracy AND f1 both 0.61
      expect(find.text('59%'), findsOneWidget); // precision
      expect(find.text('63%'), findsOneWidget); // recall
      expect(find.text('64%'), findsOneWidget); // roc-auc
      expect(find.text('0.55'), findsOneWidget); // buy threshold
      expect(find.text('0.45'), findsOneWidget); // sell threshold
    });

    testWidgets('null metrics render as N/A, never fabricated', (tester) async {
      final repository = _FakeStrategyRepository()
        ..detailToReturn = const MLModelDetail(
          symbol: 'AAPL',
          modelName: 'xgboost_signal_v1',
          modelVersion: '1.0',
          trainedAt: '2026-08-01T00:00:00Z',
          accuracy: null,
          precision: null,
          recall: null,
          f1: null,
          rocAuc: null,
          buyThreshold: 0.6,
          sellThreshold: 0.4,
        );

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Prob');
      await tester.pumpAndSettle();
      await _selectLeftModel(tester, 'xgboost_signal_v1');
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('conditionLeftMlModelDetailContent_entry_0')),
          findsOneWidget);
      expect(find.text('N/A'),
          findsNWidgets(5)); // accuracy/precision/recall/f1/roc-auc
      expect(find.text('0%'), findsNothing);
    });

    testWidgets('shows loading state while detail is being fetched',
        (tester) async {
      final repository = _FakeStrategyRepository()
        ..neverResolveGetModelDetail = true;

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();
      await _selectLeftModel(tester, 'xgboost_signal_v1');
      await tester.pump();

      expect(find.byKey(const Key('conditionLeftMlModelDetailLoading_entry_0')),
          findsOneWidget);
      expect(find.text('Loading model details...'), findsOneWidget);
    });

    testWidgets('shows error state with retry button when detail fails to load',
        (tester) async {
      final repository = _FakeStrategyRepository()
        ..shouldThrowOnGetModelDetail = true;

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();
      await _selectLeftModel(tester, 'xgboost_signal_v1');
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('conditionLeftMlModelDetailError_entry_0')),
          findsOneWidget);
      expect(find.text('Unable to load model details.'), findsOneWidget);
      expect(find.byKey(const Key('conditionLeftMlModelDetailRetry_entry_0')),
          findsOneWidget);
    });

    testWidgets('retry button re-fetches model detail after a failure',
        (tester) async {
      final repository = _FakeStrategyRepository()
        ..shouldThrowOnGetModelDetail = true;

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();
      await _selectLeftModel(tester, 'xgboost_signal_v1');
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('conditionLeftMlModelDetailError_entry_0')),
          findsOneWidget);

      repository.shouldThrowOnGetModelDetail = false;
      await tester.ensureVisible(
          find.byKey(const Key('conditionLeftMlModelDetailRetry_entry_0')));
      await tester.tap(
          find.byKey(const Key('conditionLeftMlModelDetailRetry_entry_0')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('conditionLeftMlModelDetailContent_entry_0')),
          findsOneWidget);
      expect(repository.getMlModelDetailCallCount, greaterThan(1));
    });

    testWidgets('changing to a different model clears the old detail card',
        (tester) async {
      final repository = _FakeStrategyRepository()
        ..modelsToReturn = const [
          MLModelSummary(
            symbol: 'AAPL',
            modelName: 'model_a',
            modelVersion: '1.0',
            trainedAt: '2026-08-01T00:00:00Z',
          ),
          MLModelSummary(
            symbol: 'AAPL',
            modelName: 'model_b',
            modelVersion: '1.0',
            trainedAt: '2026-08-01T00:00:00Z',
          ),
        ];

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();
      await _selectLeftModel(tester, 'model_a');
      await tester.pumpAndSettle();

      expect(repository.lastDetailModelName, 'model_a');

      await _selectLeftModel(tester, 'model_b');
      await tester.pumpAndSettle();

      expect(repository.lastDetailModelName, 'model_b');
      // The card content is keyed per (symbol, modelName) -- only one instance
      // should ever exist at a time, never both model_a's and model_b's stacked.
      expect(find.byKey(const Key('conditionLeftMlModelDetailContent_entry_0')),
          findsOneWidget);
    });

    testWidgets(
        'selecting "Default model" shows no detail card and triggers no request',
        (
      tester,
    ) async {
      final repository = _FakeStrategyRepository();

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();

      // Default model is already selected by default (no explicit tap needed).
      expect(find.byKey(const Key('conditionLeftMlModelDetailContent_entry_0')),
          findsNothing);
      expect(find.byKey(const Key('conditionLeftMlModelDetailLoading_entry_0')),
          findsNothing);
      expect(repository.getMlModelDetailCallCount, 0);
    });

    testWidgets('empty model list never shows a detail card', (tester) async {
      final repository = _FakeStrategyRepository()..modelsToReturn = const [];

      await _pumpPage(tester, repository);
      await tester.pumpAndSettle();
      await _selectLeftOperandType(tester, 'ML Signal');
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('conditionLeftMlModelsEmpty_entry_0')),
          findsOneWidget);
      expect(find.byKey(const Key('conditionLeftMlModelDetailContent_entry_0')),
          findsNothing);
      expect(repository.getMlModelDetailCallCount, 0);
    });
  });
}
