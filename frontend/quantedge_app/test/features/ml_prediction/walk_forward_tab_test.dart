// Widget tests: WalkForwardTab (POST /ml/return-prediction/walk-forward)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/core/models/trade.dart';
import 'package:quantedge_app/features/ml_prediction/data/ml_repository.dart';
import 'package:quantedge_app/features/ml_prediction/domain/walk_forward_result.dart';
import 'package:quantedge_app/features/ml_prediction/presentation/providers/ml_provider.dart';
import 'package:quantedge_app/features/ml_prediction/presentation/widgets/walk_forward_tab.dart';

class _FakeMlRepository extends MlRepository {
  _FakeMlRepository({this.includeTrades = false, this.unavailableReason})
      : super(Dio());

  final bool includeTrades;
  final String? unavailableReason;
  int callCount = 0;
  int historicalCallCount = 0;
  String? lastHistoricalSymbol;

  @override
  Future<WalkForwardResult> runWalkForward({
    required List<List<double>> features,
    required List<double> prices,
    int trainingWindow = 252,
    int predictionHorizon = 1,
    int retrainEvery = 20,
    int? minTrainingObservations,
    String windowMode = 'rolling',
    double threshold = 0.0,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    bool includeTrades = false,
  }) async {
    callCount++;
    return _result(
        trainingWindow, predictionHorizon, retrainEvery, windowMode, threshold);
  }

  @override
  Future<WalkForwardResult> runWalkForwardFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    int trainingWindow = 252,
    int predictionHorizon = 1,
    int retrainEvery = 20,
    int? minTrainingObservations,
    String windowMode = 'rolling',
    double threshold = 0.0,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    bool includeTrades = false,
  }) async {
    historicalCallCount++;
    lastHistoricalSymbol = symbol;
    if (unavailableReason != null) {
      throw MlDataUnavailableException(unavailableReason!);
    }
    return _result(
        trainingWindow, predictionHorizon, retrainEvery, windowMode, threshold);
  }

  WalkForwardResult _result(
    int trainingWindow,
    int predictionHorizon,
    int retrainEvery,
    String windowMode,
    double threshold,
  ) {
    return WalkForwardResult(
      trainingWindow: trainingWindow,
      predictionHorizon: predictionHorizon,
      retrainEvery: retrainEvery,
      windowMode: windowMode,
      threshold: threshold,
      numPredictions: 10,
      numEvaluablePredictions: 10,
      predictedReturns: const [0.01, 0.02],
      actualReturns: const [0.012, 0.018],
      predictionIndices: const [60, 70],
      mlMse: 0.0001,
      mlRmse: 0.01,
      mlMae: 0.008,
      mlRSquared: 0.5,
      totalReturn: 0.08,
      annualizedReturn: 0.15,
      annualizedVolatility: 0.2,
      sharpeRatio: 0.75,
      maxDrawdown: -0.05,
      numTrades: 4,
      winRate: 0.5,
      equityCurve: const [10000, 10200, 10800],
      trades: includeTrades
          ? const [
              Trade(
                entryIndex: 60,
                exitIndex: 65,
                direction: 'long',
                returnPct: 0.02,
                holdingPeriods: 5,
                isOpenAtEnd: false,
                entryDate: null,
                exitDate: null,
              ),
            ]
          : null,
      tradeStats: null,
    );
  }
}

Future<void> _pump(WidgetTester tester, MlRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [mlRepositoryProvider.overrideWithValue(repository)],
      child: const MaterialApp(home: Scaffold(body: WalkForwardTab())),
    ),
  );
}

void main() {
  group('WalkForwardTab', () {
    testWidgets('successful run renders backtest result and equity curve',
        (tester) async {
      final repository = _FakeMlRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('walkForwardRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('walkForwardResult')), findsOneWidget);
      expect(find.textContaining('0.750'), findsOneWidget);
      expect(find.byKey(const Key('tradeDataTable')), findsNothing);
    });

    testWidgets(
        'include-trades checkbox renders TradeTable when trades returned',
        (tester) async {
      final repository = _FakeMlRepository(includeTrades: true);
      await _pump(tester, repository);

      await tester
          .tap(find.byKey(const Key('walkForwardIncludeTradesCheckbox')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('walkForwardRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('tradeDataTable')), findsOneWidget);
    });

    testWidgets(
        'invalid numeric input shows SnackBar and does not call repository',
        (tester) async {
      final repository = _FakeMlRepository();
      await _pump(tester, repository);

      await tester.enterText(
          find.byKey(const Key('walkForwardTrainingWindowField')), 'abc');
      await tester.tap(find.byKey(const Key('walkForwardRunButton')));
      await tester.pump();

      expect(find.byType(SnackBar), findsOneWidget);
      expect(repository.callCount, 0);
    });

    testWidgets(
        'real data source reveals selector and runs historical walk-forward',
        (tester) async {
      final repository = _FakeMlRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      expect(find.byKey(const Key('historicalDataSelectorSymbolField')),
          findsOneWidget);

      await tester.enterText(
        find.byKey(const Key('historicalDataSelectorSymbolField')),
        'MSFT',
      );
      await tester
          .tap(find.byKey(const Key('historicalDataSelectorStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      await tester
          .tap(find.byKey(const Key('historicalDataSelectorEndDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const Key('walkForwardRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('walkForwardRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastHistoricalSymbol, 'MSFT');
      expect(repository.callCount, 0);
      expect(find.byKey(const Key('walkForwardResult')), findsOneWidget);
    });

    testWidgets('real data source shows backend reason when unavailable',
        (tester) async {
      final repository = _FakeMlRepository(
        unavailableReason:
            'Only 30 historical observation(s) available for MSFT.',
      );
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      await tester.enterText(
        find.byKey(const Key('historicalDataSelectorSymbolField')),
        'MSFT',
      );
      await tester
          .tap(find.byKey(const Key('historicalDataSelectorStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      await tester
          .tap(find.byKey(const Key('historicalDataSelectorEndDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const Key('walkForwardRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('walkForwardRunButton')));
      await tester.pump();
      await tester.pump();

      expect(
        find.textContaining(
            'Only 30 historical observation(s) available for MSFT.'),
        findsOneWidget,
      );
    });
  });
}
