// Widget tests: ReturnPredictionTab (POST /ml/return-prediction)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/ml_prediction/data/ml_repository.dart';
import 'package:quantedge_app/features/ml_prediction/domain/return_prediction_result.dart';
import 'package:quantedge_app/features/ml_prediction/presentation/providers/ml_provider.dart';
import 'package:quantedge_app/features/ml_prediction/presentation/widgets/return_prediction_tab.dart';

class _FakeMlRepository extends MlRepository {
  _FakeMlRepository({this.shouldThrow = false, this.unavailableReason})
      : super(Dio());

  final bool shouldThrow;
  final String? unavailableReason;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  int compareCallCount = 0;
  String? lastHistoricalSymbol;

  static const _result = ReturnPredictionResult(
    predictions: [0.01, -0.02, 0.03],
    actualReturns: [0.012, -0.018, 0.028],
    mse: 0.0001,
    rmse: 0.01,
    mae: 0.008,
    rSquared: 0.65,
    trainSize: 160,
    testSize: 40,
    featureNames: ['prev_close', 'day_index'],
    modelType: 'xgboost',
    featureImportance: {'prev_close': 0.7, 'day_index': 0.3},
  );

  @override
  Future<ReturnPredictionResult> predictReturn({
    required List<List<double>> features,
    required List<double> targetReturns,
    double testSizeRatio = 0.2,
    List<String>? featureNames,
    String modelType = 'xgboost',
    bool tuneHyperparameters = false,
  }) async {
    demoCallCount++;
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return _result;
  }

  @override
  Future<ReturnPredictionResult> predictReturnFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    int predictionHorizon = 1,
    double testSizeRatio = 0.2,
    String modelType = 'xgboost',
    bool tuneHyperparameters = false,
  }) async {
    historicalCallCount++;
    lastHistoricalSymbol = symbol;
    if (unavailableReason != null) {
      throw MlDataUnavailableException(unavailableReason!);
    }
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return _result;
  }

  @override
  Future<List<ReturnPredictionResult>> compareReturnPredictionModels({
    required List<List<double>> features,
    required List<double> targetReturns,
    double testSizeRatio = 0.2,
    List<String>? featureNames,
    List<String> modelTypes = const ['xgboost', 'random_forest'],
    bool tuneHyperparameters = false,
  }) async {
    compareCallCount++;
    return [
      _result,
      const ReturnPredictionResult(
        predictions: [0.02],
        actualReturns: [0.021],
        mse: 0.0002,
        rmse: 0.014,
        mae: 0.01,
        rSquared: 0.55,
        trainSize: 160,
        testSize: 40,
        featureNames: ['prev_close', 'day_index'],
        modelType: 'random_forest',
      ),
    ];
  }
}

Future<void> _pump(WidgetTester tester, MlRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [mlRepositoryProvider.overrideWithValue(repository)],
      child: const MaterialApp(home: Scaffold(body: ReturnPredictionTab())),
    ),
  );
}

void main() {
  group('ReturnPredictionTab', () {
    testWidgets('successful run renders model evaluation metrics',
        (tester) async {
      final repository = _FakeMlRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('returnPredictionRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('returnPredictionResult')), findsOneWidget);
      expect(find.textContaining('0.650'), findsOneWidget);
      expect(find.textContaining('160 / 40'), findsOneWidget);
    });

    testWidgets('error shows message instead of crashing', (tester) async {
      final repository = _FakeMlRepository(shouldThrow: true);
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('returnPredictionRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('returnPredictionError')), findsOneWidget);
    });

    testWidgets(
        'real data source reveals selector and runs historical prediction',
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
          .ensureVisible(find.byKey(const Key('returnPredictionRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('returnPredictionRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastHistoricalSymbol, 'MSFT');
      expect(repository.demoCallCount, 0);
      expect(find.byKey(const Key('returnPredictionResult')), findsOneWidget);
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
          .ensureVisible(find.byKey(const Key('returnPredictionRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('returnPredictionRunButton')));
      await tester.pump();
      await tester.pump();

      expect(
        find.textContaining(
            'Only 30 historical observation(s) available for MSFT.'),
        findsOneWidget,
      );
    });

    testWidgets('successful run shows feature importance card', (tester) async {
      final repository = _FakeMlRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('returnPredictionRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('returnPredictionFeatureImportance')),
          findsOneWidget);
    });

    testWidgets('compare algorithms button renders comparison table',
        (tester) async {
      final repository = _FakeMlRepository();
      await _pump(tester, repository);

      await tester
          .tap(find.byKey(const Key('returnPredictionCompareModelsButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.compareCallCount, 1);
      expect(find.byKey(const Key('returnPredictionComparisonResult')),
          findsOneWidget);
      expect(find.text('xgboost'), findsOneWidget);
      expect(find.text('random_forest'), findsOneWidget);
    });
  });
}
