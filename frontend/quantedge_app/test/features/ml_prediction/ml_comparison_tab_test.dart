// Widget tests: MlComparisonTab (POST /ml/return-prediction/compare)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/ml_prediction/data/ml_repository.dart';
import 'package:quantedge_app/features/ml_prediction/domain/ml_comparison_result.dart';
import 'package:quantedge_app/features/ml_prediction/presentation/providers/ml_provider.dart';
import 'package:quantedge_app/features/ml_prediction/presentation/widgets/ml_comparison_tab.dart';

class _FakeMlRepository extends MlRepository {
  _FakeMlRepository({this.mlOutperformed = true, this.unavailableReason})
      : super(Dio());

  final bool mlOutperformed;
  final String? unavailableReason;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  String? lastHistoricalSymbol;

  @override
  Future<MlComparisonResult> compareToBaseline({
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
    demoCallCount++;
    return _result();
  }

  @override
  Future<MlComparisonResult> compareToBaselineFromHistoricalData({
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
    return _result();
  }

  MlComparisonResult _result() {
    return MlComparisonResult(
      mlTotalReturn: 0.08,
      baselineTotalReturn: 0.05,
      returnDifference: 0.03,
      mlAnnualizedReturn: 0.15,
      baselineAnnualizedReturn: 0.10,
      mlVolatility: 0.2,
      baselineVolatility: 0.18,
      volatilityDifference: 0.02,
      mlSharpeRatio: 0.75,
      baselineSharpeRatio: 0.55,
      sharpeDifference: 0.2,
      mlMaxDrawdown: -0.05,
      baselineMaxDrawdown: -0.08,
      drawdownDifference: 0.03,
      mlNumTrades: 4,
      baselineNumTrades: 1,
      mlWinRate: 0.5,
      baselineWinRate: 1.0,
      mlOutperformed: mlOutperformed,
      mlMse: 0.0001,
      mlRmse: 0.01,
      mlMae: 0.008,
      mlRSquared: 0.5,
      mlTrades: null,
      mlTradeStats: null,
      baselineTrades: null,
      baselineTradeStats: null,
    );
  }
}

Future<void> _pump(WidgetTester tester, MlRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [mlRepositoryProvider.overrideWithValue(repository)],
      child: const MaterialApp(home: Scaffold(body: MlComparisonTab())),
    ),
  );
}

void main() {
  group('MlComparisonTab', () {
    testWidgets('renders side-by-side comparison table with backend fields',
        (tester) async {
      final repository = _FakeMlRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('mlComparisonRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('mlComparisonResult')), findsOneWidget);
      expect(find.text('ML'), findsOneWidget);
      expect(find.text('Buy & Hold'), findsOneWidget);
      expect(find.text('ML strategy outperformed Buy & Hold on total return'),
          findsOneWidget);
    });

    testWidgets('shows non-outperform message when ml_outperformed is false',
        (tester) async {
      final repository = _FakeMlRepository(mlOutperformed: false);
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('mlComparisonRunButton')));
      await tester.pump();
      await tester.pump();

      expect(
        find.text('ML strategy did NOT outperform Buy & Hold on total return'),
        findsOneWidget,
      );
    });

    testWidgets(
        'real data source reveals selector and runs historical comparison',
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

      await tester
          .ensureVisible(find.byKey(const Key('mlComparisonRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('mlComparisonRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastHistoricalSymbol, 'MSFT');
      expect(repository.demoCallCount, 0);
      expect(find.byKey(const Key('mlComparisonResult')), findsOneWidget);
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

      await tester
          .ensureVisible(find.byKey(const Key('mlComparisonRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('mlComparisonRunButton')));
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
