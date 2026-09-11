// Widget test: RiskAnalyticsPage (redesign -- dark fintech tab bar).
//
// Verifies the restyled TabBar still switches between the three
// UNCHANGED tabs (VaR/Monte Carlo/Stress Testing), each backed by its
// own existing repository calls -- no new state management introduced.

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/risk_analytics/data/risk_analytics_repository.dart';
import 'package:quantedge_app/features/risk_analytics/presentation/pages/risk_analytics_page.dart';
import 'package:quantedge_app/features/risk_analytics/presentation/providers/risk_analytics_provider.dart';

class _FakeRiskAnalyticsRepository extends RiskAnalyticsRepository {
  _FakeRiskAnalyticsRepository() : super(Dio());
}

Future<void> _pump(WidgetTester tester) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        riskAnalyticsRepositoryProvider
            .overrideWithValue(_FakeRiskAnalyticsRepository()),
      ],
      child: const MaterialApp(home: Scaffold(body: RiskAnalyticsPage())),
    ),
  );
}

void main() {
  testWidgets('renders all 3 tabs and defaults to Value at Risk',
      (tester) async {
    await _pump(tester);
    await tester.pump();

    expect(find.text('Value at Risk'), findsOneWidget);
    expect(find.text('Monte Carlo'), findsOneWidget);
    expect(find.text('Stress Testing'), findsOneWidget);
    expect(find.byKey(const Key('varCalculateButton')), findsOneWidget);
  });

  testWidgets('tapping a tab switches to that tab\'s content', (tester) async {
    await _pump(tester);
    await tester.pump();

    await tester.tap(find.text('Monte Carlo'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('monteCarloRunButton')), findsOneWidget);

    await tester.tap(find.text('Stress Testing'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('stressTestRunButton')), findsOneWidget);
  });
}
