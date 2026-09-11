// Widget tests: MonteCarloTab (POST /risk/monte-carlo, POST /risk/monte-carlo/historical)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/risk_analytics/data/risk_analytics_repository.dart';
import 'package:quantedge_app/features/risk_analytics/domain/monte_carlo_result.dart';
import 'package:quantedge_app/features/risk_analytics/presentation/providers/risk_analytics_provider.dart';
import 'package:quantedge_app/features/risk_analytics/presentation/widgets/monte_carlo_tab.dart';

class _FakeRiskAnalyticsRepository extends RiskAnalyticsRepository {
  _FakeRiskAnalyticsRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  String? lastHistoricalSymbol;

  static const _result = MonteCarloResult(
    meanFinalPrice: 110.0,
    medianFinalPrice: 108.0,
    percentile5: 90.0,
    percentile95: 130.0,
    var95: 0.15,
    probabilityOfLoss: 0.3,
  );

  @override
  Future<MonteCarloResult> runMonteCarlo({
    required double initialPrice,
    required double expectedReturn,
    required double volatility,
    double timeHorizonYears = 1.0,
    int numSimulations = 10000,
  }) async {
    demoCallCount++;
    return _result;
  }

  @override
  Future<MonteCarloHistoricalResult> runMonteCarloFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    double timeHorizonYears = 1.0,
    int numSimulations = 10000,
  }) async {
    historicalCallCount++;
    lastHistoricalSymbol = symbol;
    if (unavailableReason != null) {
      throw RiskDataUnavailableException(unavailableReason!);
    }
    return const MonteCarloHistoricalResult(
      result: _result,
      initialPrice: 175.0,
      expectedReturn: 0.12,
      volatility: 0.25,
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
      child: const MaterialApp(home: Scaffold(body: MonteCarloTab())),
    ),
  );
}

void main() {
  group('MonteCarloTab', () {
    testWidgets('defaults to demo mode and simulates from manual params',
        (tester) async {
      final repository = _FakeRiskAnalyticsRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('monteCarloRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.demoCallCount, 1);
      expect(repository.historicalCallCount, 0);
      expect(find.byKey(const Key('monteCarloResultCard')), findsOneWidget);
    });

    testWidgets('renders the simulated range bar using real P5/median/P95',
        (tester) async {
      final repository = _FakeRiskAnalyticsRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('monteCarloRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('monteCarloRangeBar')), findsOneWidget);
      expect(find.text('P5: \$90.00'), findsOneWidget);
      expect(find.text('Median: \$108.00'), findsOneWidget);
      expect(find.text('P95: \$130.00'), findsOneWidget);
    });

    testWidgets('real mode reveals selector and simulates from historical data',
        (tester) async {
      final repository = _FakeRiskAnalyticsRepository();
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

      await tester.ensureVisible(find.byKey(const Key('monteCarloRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('monteCarloRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastHistoricalSymbol, 'MSFT');
      expect(repository.demoCallCount, 0);
      expect(find.byKey(const Key('monteCarloHistoricalResultCard')),
          findsOneWidget);
    });

    testWidgets(
        'real mode shows backend unavailable reason, not a fabricated result',
        (tester) async {
      final repository = _FakeRiskAnalyticsRepository(
        unavailableReason:
            'Only 1 historical observation(s) available for MSFT.',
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

      await tester.ensureVisible(find.byKey(const Key('monteCarloRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('monteCarloRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('monteCarloErrorMessage')), findsOneWidget);
      expect(
        find.textContaining(
            'Only 1 historical observation(s) available for MSFT.'),
        findsOneWidget,
      );
      expect(find.byKey(const Key('monteCarloHistoricalResultCard')),
          findsNothing);
    });
  });
}
