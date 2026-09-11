// Widget tests: RebalancingTab (POST /portfolio-theory/rebalance/historical)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/portfolio_theory/data/portfolio_theory_repository.dart';
import 'package:quantedge_app/features/portfolio_theory/domain/rebalancing_result.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/providers/portfolio_theory_provider.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/widgets/rebalancing_tab.dart';

class _FakeRepository extends PortfolioTheoryRepository {
  _FakeRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int callCount = 0;
  List<String>? lastSymbols;
  String? lastMode;
  String? lastFrequency;
  double? lastThreshold;
  double? lastTransactionCostPct;
  double? lastFixedFee;

  static final _result = RebalancingResult(
    netEquityCurve: [10000, 10100, 10250],
    grossEquityCurve: [10000, 10100, 10260],
    totalReturn: 0.025,
    grossReturn: 0.026,
    annualizedReturn: 0.12,
    annualizedVolatility: 0.15,
    sharpeRatio: 0.8,
    sortinoRatio: 0.9,
    maxDrawdown: 0.05,
    numRebalances: 2,
    totalTurnover: 0.15,
    totalTransactionCost: 10.0,
    events: [
      RebalanceEvent(
          date: DateTime(2024, 2, 1),
          reason: 'PERIODIC',
          turnover: 0.08,
          cost: 5.0),
      RebalanceEvent(
          date: DateTime(2024, 3, 1),
          reason: 'PERIODIC',
          turnover: 0.07,
          cost: 5.0),
    ],
  );

  @override
  Future<RebalancingResult> runPortfolioRebalancingFromHistoricalData({
    required List<String> symbols,
    required DateTime startDate,
    required DateTime endDate,
    required List<double> targetWeights,
    required String mode,
    String? frequency,
    double? threshold,
    List<double>? initialWeights,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    double spreadCostPct = 0.0,
    double fixedFee = 0.0,
  }) async {
    callCount++;
    lastSymbols = symbols;
    lastMode = mode;
    lastFrequency = frequency;
    lastThreshold = threshold;
    lastTransactionCostPct = transactionCostPct;
    lastFixedFee = fixedFee;
    if (unavailableReason != null) {
      throw PortfolioTheoryDataUnavailableException(unavailableReason!);
    }
    return _result;
  }
}

Future<void> _pickDates(WidgetTester tester) async {
  await tester
      .ensureVisible(find.byKey(const Key('multiSymbolStartDateButton')));
  await tester.pump();
  await tester.tap(find.byKey(const Key('multiSymbolStartDateButton')));
  await tester.pumpAndSettle();
  await tester.tap(find.text('OK'));
  await tester.pumpAndSettle();
  await tester.ensureVisible(find.byKey(const Key('multiSymbolEndDateButton')));
  await tester.pump();
  await tester.tap(find.byKey(const Key('multiSymbolEndDateButton')));
  await tester.pumpAndSettle();
  await tester.tap(find.text('OK'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
      'runs periodic monthly rebalance and renders result + events table',
      (tester) async {
    final repository = _FakeRepository();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          portfolioTheoryRepositoryProvider.overrideWithValue(repository)
        ],
        child: const MaterialApp(home: Scaffold(body: RebalancingTab())),
      ),
    );

    expect(find.byKey(const Key('multiSymbolField_0')), findsOneWidget);
    await _pickDates(tester);

    await tester.ensureVisible(find.byKey(const Key('rebalancingRunButton')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('rebalancingRunButton')));
    await tester.pump();
    await tester.pump();

    expect(repository.callCount, 1);
    expect(repository.lastSymbols, ['AAPL', 'MSFT', 'NVDA']);
    expect(repository.lastMode, 'PERIODIC');
    expect(repository.lastFrequency, 'MONTHLY');
    expect(repository.lastTransactionCostPct, 0.0);
    expect(find.byKey(const Key('rebalancingResult')), findsOneWidget);
    expect(find.byKey(const Key('rebalancingEventsTable')), findsOneWidget);
    expect(find.text('Number of Rebalances'), findsOneWidget);
  });

  testWidgets(
      'switching to threshold mode sends threshold instead of frequency',
      (tester) async {
    final repository = _FakeRepository();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          portfolioTheoryRepositoryProvider.overrideWithValue(repository)
        ],
        child: const MaterialApp(home: Scaffold(body: RebalancingTab())),
      ),
    );

    await _pickDates(tester);
    await tester.tap(find.text('Threshold'));
    await tester.pump();
    expect(find.byKey(const Key('rebalancingThresholdField')), findsOneWidget);

    await tester.ensureVisible(find.byKey(const Key('rebalancingRunButton')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('rebalancingRunButton')));
    await tester.pump();
    await tester.pump();

    expect(repository.lastMode, 'THRESHOLD');
    expect(repository.lastFrequency, null);
    expect(repository.lastThreshold, 0.05);
  });

  testWidgets('transaction costs disabled by default, enabling reveals fields',
      (tester) async {
    final repository = _FakeRepository();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          portfolioTheoryRepositoryProvider.overrideWithValue(repository)
        ],
        child: const MaterialApp(home: Scaffold(body: RebalancingTab())),
      ),
    );

    expect(find.byKey(const Key('rebalancingCommissionField')), findsNothing);
    await tester.ensureVisible(
        find.byKey(const Key('rebalancingTransactionCostsToggle')));
    await tester.pump();
    await tester
        .tap(find.byKey(const Key('rebalancingTransactionCostsToggle')));
    await tester.pump();
    expect(find.byKey(const Key('rebalancingCommissionField')), findsOneWidget);

    await tester.enterText(
        find.byKey(const Key('rebalancingFixedFeeField')), '2.5');
    await _pickDates(tester);

    await tester.ensureVisible(find.byKey(const Key('rebalancingRunButton')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('rebalancingRunButton')));
    await tester.pump();
    await tester.pump();

    expect(repository.lastFixedFee, 2.5);
  });

  testWidgets('backend unavailable reason shown, not a fabricated result',
      (tester) async {
    final repository =
        _FakeRepository(unavailableReason: 'MSFT: rate limited.');
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          portfolioTheoryRepositoryProvider.overrideWithValue(repository)
        ],
        child: const MaterialApp(home: Scaffold(body: RebalancingTab())),
      ),
    );

    await _pickDates(tester);
    await tester.ensureVisible(find.byKey(const Key('rebalancingRunButton')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('rebalancingRunButton')));
    await tester.pump();
    await tester.pump();

    expect(find.byKey(const Key('rebalancingError')), findsOneWidget);
    expect(find.byKey(const Key('rebalancingResult')), findsNothing);
  });
}
