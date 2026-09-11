// Widget tests: PortfolioMetricsTab (POST /portfolio-theory/metrics)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/portfolio_theory/data/portfolio_theory_repository.dart';
import 'package:quantedge_app/features/portfolio_theory/domain/portfolio_metrics_result.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/providers/portfolio_theory_provider.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/widgets/portfolio_metrics_tab.dart';

class _FakeRepository extends PortfolioTheoryRepository {
  _FakeRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  List<String>? lastSymbols;

  static const _result = PortfolioMetricsResult(
    expectedReturn: 0.0006,
    variance: 0.00012,
    volatility: 0.011,
    sharpeRatio: 0.55,
    covarianceMatrix: [
      [0.0001, 0.00002, 0.00003],
      [0.00002, 0.00015, 0.00001],
      [0.00003, 0.00001, 0.0002],
    ],
    correlationMatrix: [
      [1.0, 0.2, 0.3],
      [0.2, 1.0, 0.1],
      [0.3, 0.1, 1.0],
    ],
  );

  @override
  Future<PortfolioMetricsResult> getPortfolioMetrics({
    required List<List<double>> returnsMatrix,
    required List<double> weights,
    double riskFreeRate = 0.02,
  }) async {
    demoCallCount++;
    return _result;
  }

  @override
  Future<PortfolioMetricsResult> getPortfolioMetricsFromHistoricalData({
    required List<String> symbols,
    required DateTime startDate,
    required DateTime endDate,
    required List<double> weights,
    double riskFreeRate = 0.02,
  }) async {
    historicalCallCount++;
    lastSymbols = symbols;
    if (unavailableReason != null) {
      throw PortfolioTheoryDataUnavailableException(unavailableReason!);
    }
    return _result;
  }
}

void main() {
  testWidgets(
      'PortfolioMetricsTab renders metrics and covariance/correlation matrices',
      (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          portfolioTheoryRepositoryProvider.overrideWithValue(_FakeRepository())
        ],
        child: const MaterialApp(home: Scaffold(body: PortfolioMetricsTab())),
      ),
    );

    await tester.tap(find.byKey(const Key('portfolioMetricsRunButton')));
    await tester.pump();
    await tester.pump();

    expect(find.byKey(const Key('portfolioMetricsResult')), findsOneWidget);
    expect(find.text('Covariance Matrix'), findsOneWidget);
    expect(find.text('Correlation Matrix'), findsOneWidget);
    expect(find.text('Sharpe Ratio'), findsOneWidget);
  });

  testWidgets(
      'real mode reveals multi-symbol selector and evaluates historical data',
      (tester) async {
    final repository = _FakeRepository();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          portfolioTheoryRepositoryProvider.overrideWithValue(repository)
        ],
        child: const MaterialApp(home: Scaffold(body: PortfolioMetricsTab())),
      ),
    );

    await tester.tap(find.text('Real (historical)'));
    await tester.pump();
    expect(find.byKey(const Key('multiSymbolField_0')), findsOneWidget);

    await tester.tap(find.byKey(const Key('multiSymbolStartDateButton')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('multiSymbolEndDateButton')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();

    await tester
        .ensureVisible(find.byKey(const Key('portfolioMetricsRunButton')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('portfolioMetricsRunButton')));
    await tester.pump();
    await tester.pump();

    expect(repository.historicalCallCount, 1);
    expect(repository.lastSymbols, ['AAPL', 'MSFT']);
    expect(repository.demoCallCount, 0);
    expect(find.byKey(const Key('portfolioMetricsResult')), findsOneWidget);
  });

  testWidgets(
      'real mode shows backend unavailable reason, not a fabricated result',
      (tester) async {
    final repository = _FakeRepository(
      unavailableReason: 'AAPL: Only 1 historical observation(s) available.',
    );
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          portfolioTheoryRepositoryProvider.overrideWithValue(repository)
        ],
        child: const MaterialApp(home: Scaffold(body: PortfolioMetricsTab())),
      ),
    );

    await tester.tap(find.text('Real (historical)'));
    await tester.pump();
    await tester.tap(find.byKey(const Key('multiSymbolStartDateButton')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('multiSymbolEndDateButton')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('OK'));
    await tester.pumpAndSettle();

    await tester
        .ensureVisible(find.byKey(const Key('portfolioMetricsRunButton')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('portfolioMetricsRunButton')));
    await tester.pump();
    await tester.pump();

    expect(find.byKey(const Key('portfolioMetricsError')), findsOneWidget);
    expect(find.byKey(const Key('portfolioMetricsResult')), findsNothing);
  });
}
