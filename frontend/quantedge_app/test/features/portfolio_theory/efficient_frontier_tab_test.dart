// Widget tests: EfficientFrontierTab (POST /portfolio-theory/efficient-frontier, .../historical)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/portfolio_theory/data/portfolio_theory_repository.dart';
import 'package:quantedge_app/features/portfolio_theory/domain/frontier_point.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/providers/portfolio_theory_provider.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/widgets/efficient_frontier_tab.dart';

class _FakeRepository extends PortfolioTheoryRepository {
  _FakeRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  List<String>? lastSymbols;

  static const _points = [
    FrontierPoint(targetReturn: 0.05, volatility: 0.1, weights: [0.5, 0.5]),
    FrontierPoint(targetReturn: 0.08, volatility: 0.15, weights: [0.3, 0.7]),
  ];

  @override
  Future<List<FrontierPoint>> getEfficientFrontier({
    required List<List<double>> returnsMatrix,
    int numPoints = 20,
  }) async {
    demoCallCount++;
    return _points;
  }

  @override
  Future<List<FrontierPoint>> getEfficientFrontierFromHistoricalData({
    required List<String> symbols,
    required DateTime startDate,
    required DateTime endDate,
    int numPoints = 20,
  }) async {
    historicalCallCount++;
    lastSymbols = symbols;
    if (unavailableReason != null) {
      throw PortfolioTheoryDataUnavailableException(unavailableReason!);
    }
    return _points;
  }
}

Future<void> _pump(
    WidgetTester tester, PortfolioTheoryRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        portfolioTheoryRepositoryProvider.overrideWithValue(repository)
      ],
      child: const MaterialApp(home: Scaffold(body: EfficientFrontierTab())),
    ),
  );
}

void main() {
  group('EfficientFrontierTab', () {
    testWidgets('defaults to demo mode and builds frontier from synthetic data',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('efficientFrontierRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.demoCallCount, 1);
      expect(repository.historicalCallCount, 0);
      expect(find.byKey(const Key('efficientFrontierChart')), findsOneWidget);
    });

    testWidgets(
        'real mode reveals multi-symbol selector and builds historical frontier',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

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
          .ensureVisible(find.byKey(const Key('efficientFrontierRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('efficientFrontierRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastSymbols, ['AAPL', 'MSFT']);
      expect(repository.demoCallCount, 0);
      expect(find.byKey(const Key('efficientFrontierChart')), findsOneWidget);
    });

    testWidgets(
        'real mode shows backend unavailable reason, not a fabricated result',
        (tester) async {
      final repository = _FakeRepository(
        unavailableReason: 'AAPL: Only 1 historical observation(s) available.',
      );
      await _pump(tester, repository);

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
          .ensureVisible(find.byKey(const Key('efficientFrontierRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('efficientFrontierRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('efficientFrontierErrorMessage')),
          findsOneWidget);
      expect(find.byKey(const Key('efficientFrontierChart')), findsNothing);
    });
  });
}
