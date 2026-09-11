// Widget test: MlPredictionPage (redesign -- dark fintech tab bar).
//
// Verifies the restyled TabBar still switches between the four
// UNCHANGED tabs (Classification/Return Prediction/Walk-Forward/
// Comparison), each backed by its own existing repository calls.

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/ml_prediction/data/ml_repository.dart';
import 'package:quantedge_app/features/ml_prediction/presentation/pages/ml_prediction_page.dart';
import 'package:quantedge_app/features/ml_prediction/presentation/providers/ml_provider.dart';

class _FakeMlRepository extends MlRepository {
  _FakeMlRepository() : super(Dio());
}

Future<void> _pump(WidgetTester tester) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [mlRepositoryProvider.overrideWithValue(_FakeMlRepository())],
      child: const MaterialApp(home: Scaffold(body: MlPredictionPage())),
    ),
  );
}

void main() {
  testWidgets('renders all 4 tabs and defaults to Classification',
      (tester) async {
    await _pump(tester);
    await tester.pump();

    expect(find.text('Classification'), findsOneWidget);
    expect(find.text('Return Prediction'), findsOneWidget);
    expect(find.text('Walk-Forward'), findsOneWidget);
    expect(find.text('Comparison'), findsOneWidget);
    expect(find.byKey(const Key('classificationTrainButton')), findsOneWidget);
  });

  testWidgets('tapping a tab switches to that tab\'s content', (tester) async {
    await _pump(tester);
    await tester.pump();

    await tester.tap(find.text('Return Prediction'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('returnPredictionRunButton')), findsOneWidget);

    await tester.tap(find.text('Walk-Forward'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('walkForwardRunButton')), findsOneWidget);

    await tester.tap(find.text('Comparison'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('mlComparisonRunButton')), findsOneWidget);
  });
}
