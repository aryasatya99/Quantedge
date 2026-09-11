// Widget tests: StressTestTab (GET /risk/stress-test, POST /risk/stress-test/historical)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/risk_analytics/data/risk_analytics_repository.dart';
import 'package:quantedge_app/features/risk_analytics/domain/stress_test_result.dart';
import 'package:quantedge_app/features/risk_analytics/presentation/providers/risk_analytics_provider.dart';
import 'package:quantedge_app/features/risk_analytics/presentation/widgets/stress_test_tab.dart';

class _FakeRiskAnalyticsRepository extends RiskAnalyticsRepository {
  _FakeRiskAnalyticsRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  String? lastHistoricalSymbol;
  double? lastShares;

  static const _results = [
    StressTestResult(
      scenario: 'financial_crisis_2008',
      priceShockPercent: -0.5,
      portfolioValueBefore: 100000,
      portfolioValueAfter: 50000,
      absoluteLoss: 50000,
      percentLoss: 0.5,
    ),
  ];

  @override
  Future<List<StressTestResult>> runStressTest(double portfolioValue) async {
    demoCallCount++;
    return _results;
  }

  @override
  Future<StressTestHistoricalResult> runStressTestFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    required double shares,
  }) async {
    historicalCallCount++;
    lastHistoricalSymbol = symbol;
    lastShares = shares;
    if (unavailableReason != null) {
      throw RiskDataUnavailableException(unavailableReason!);
    }
    return StressTestHistoricalResult(
      results: _results,
      lastClose: 190.0,
      portfolioValue: 19000.0,
    );
  }
}

Future<void> _pump(
    WidgetTester tester, RiskAnalyticsRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        riskAnalyticsRepositoryProvider.overrideWithValue(repository)
      ],
      child: const MaterialApp(home: Scaffold(body: StressTestTab())),
    ),
  );
}

void main() {
  group('StressTestTab', () {
    testWidgets('defaults to demo mode and runs from manual portfolio value',
        (tester) async {
      final repository = _FakeRiskAnalyticsRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('stressTestRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.demoCallCount, 1);
      expect(repository.historicalCallCount, 0);
      expect(find.text('Financial Crisis 2008'), findsOneWidget);
    });

    testWidgets(
        'real mode reveals selector + shares field and runs from historical data',
        (tester) async {
      final repository = _FakeRiskAnalyticsRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      expect(find.byKey(const Key('historicalDataSelectorSymbolField')),
          findsOneWidget);
      expect(find.byKey(const Key('stressTestSharesField')), findsOneWidget);

      await tester.enterText(
        find.byKey(const Key('historicalDataSelectorSymbolField')),
        'MSFT',
      );
      await tester.enterText(
          find.byKey(const Key('stressTestSharesField')), '50');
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

      await tester.ensureVisible(find.byKey(const Key('stressTestRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('stressTestRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastHistoricalSymbol, 'MSFT');
      expect(repository.lastShares, 50.0);
      expect(repository.demoCallCount, 0);
      expect(find.byKey(const Key('stressTestResolvedPortfolioValue')),
          findsOneWidget);
      expect(find.textContaining('19000.00'), findsOneWidget);
      expect(find.text('Financial Crisis 2008'), findsOneWidget);
    });

    testWidgets(
        'real mode shows backend unavailable reason, not a fabricated result',
        (tester) async {
      final repository = _FakeRiskAnalyticsRepository(
        unavailableReason: 'No historical observations available for MSFT.',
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

      await tester.ensureVisible(find.byKey(const Key('stressTestRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('stressTestRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('stressTestErrorMessage')), findsOneWidget);
      expect(
        find.textContaining('No historical observations available for MSFT.'),
        findsOneWidget,
      );
      expect(find.byKey(const Key('stressTestResolvedPortfolioValue')),
          findsNothing);
    });

    testWidgets(
        'real mode without symbols/dates/shares shows validation snackbar, no call',
        (tester) async {
      final repository = _FakeRiskAnalyticsRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      await tester.enterText(
          find.byKey(const Key('historicalDataSelectorSymbolField')), '');
      await tester.ensureVisible(find.byKey(const Key('stressTestRunButton')));
      await tester.tap(find.byKey(const Key('stressTestRunButton')));
      await tester.pump();

      expect(find.byType(SnackBar), findsOneWidget);
      expect(repository.historicalCallCount, 0);
    });
  });
}
