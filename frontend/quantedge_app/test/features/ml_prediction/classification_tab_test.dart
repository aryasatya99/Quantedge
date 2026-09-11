// Widget tests: ClassificationTab (redesign -- matches the established
// dark fintech design system). No test previously existed for this
// tab; added to cover the redesigned result rendering.
//
// Verifies: (1) `mlRepositoryProvider` (POST /ml/predict-direction)
// remains the source of truth, (2) real accuracy/precision/recall and
// feature importance render, (3) errors show an explicit message.

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/ml_prediction/data/ml_repository.dart';
import 'package:quantedge_app/features/ml_prediction/domain/prediction_result.dart';
import 'package:quantedge_app/features/ml_prediction/presentation/providers/ml_provider.dart';
import 'package:quantedge_app/features/ml_prediction/presentation/widgets/classification_tab.dart';

class _FakeMlRepository extends MlRepository {
  _FakeMlRepository({this.shouldThrow = false}) : super(Dio());

  final bool shouldThrow;
  int callCount = 0;

  static const _result = PredictionResult(
    accuracy: 0.584,
    precision: 0.56,
    recall: 0.52,
    baselineAccuracy: 0.512,
    featureImportance: {'rsi_14': 0.32, 'volume_ratio': 0.18},
    trainSize: 400,
    testSize: 100,
    latestPrediction: 1,
    latestPredictionProbability: 0.64,
  );

  @override
  Future<PredictionResult> predictDirection({
    required List<double> prices,
    double testSizeRatio = 0.2,
  }) async {
    callCount++;
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return _result;
  }
}

Future<void> _pump(WidgetTester tester, MlRepository repository) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [mlRepositoryProvider.overrideWithValue(repository)],
      child: const MaterialApp(home: Scaffold(body: ClassificationTab())),
    ),
  );
}

void main() {
  testWidgets(
      'trains and renders real accuracy/precision/recall/feature importance',
      (tester) async {
    final repository = _FakeMlRepository();
    await _pump(tester, repository);
    await tester.pump();

    await tester.tap(find.byKey(const Key('classificationTrainButton')));
    await tester.pump();
    await tester.pump();

    expect(repository.callCount, 1);
    expect(find.text('UP'), findsOneWidget);
    expect(find.text('58.4%'), findsOneWidget);
    expect(find.text('rsi_14'), findsOneWidget);
    expect(find.text('Beats baseline'), findsOneWidget);
  });

  testWidgets('error from the repository shows an explicit message',
      (tester) async {
    final repository = _FakeMlRepository(shouldThrow: true);
    await _pump(tester, repository);
    await tester.pump();

    await tester.tap(find.byKey(const Key('classificationTrainButton')));
    await tester.pump();
    await tester.pump();

    expect(find.textContaining('Failed to train model'), findsOneWidget);
  });
}
