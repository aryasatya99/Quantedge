// Widget tests: KellyCalculatorPage (POST /kelly/calculate, POST /kelly/historical)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/kelly_criterion/data/kelly_repository.dart';
import 'package:quantedge_app/features/kelly_criterion/domain/kelly_result.dart';
import 'package:quantedge_app/features/kelly_criterion/presentation/pages/kelly_calculator_page.dart';
import 'package:quantedge_app/features/kelly_criterion/presentation/providers/kelly_provider.dart';

class _FakeKellyRepository extends KellyRepository {
  _FakeKellyRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int binaryCallCount = 0;
  int continuousCallCount = 0;
  int historicalCallCount = 0;
  String? lastHistoricalSymbol;

  static const _result = KellyResult(
    kellyFraction: 0.2,
    halfKellyFraction: 0.1,
    expectedGrowthRate: 0.05,
  );

  @override
  Future<KellyResult> calculateBinaryKelly({
    required double winProbability,
    required double winLossRatio,
  }) async {
    binaryCallCount++;
    return _result;
  }

  @override
  Future<KellyResult> calculateContinuousKelly({
    required double expectedReturn,
    required double variance,
  }) async {
    continuousCallCount++;
    return _result;
  }

  @override
  Future<KellyHistoricalResult> calculateKellyFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
  }) async {
    historicalCallCount++;
    lastHistoricalSymbol = symbol;
    if (unavailableReason != null) {
      throw KellyDataUnavailableException(unavailableReason!);
    }
    return const KellyHistoricalResult(
      result: _result,
      expectedReturn: 0.001,
      variance: 0.0002,
    );
  }
}

Future<void> _pump(WidgetTester tester, KellyRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [kellyRepositoryProvider.overrideWithValue(repository)],
      // KellyCalculatorPage no longer renders its own Scaffold/AppBar
      // (redesign -- it's tab-hosted inside the Quant page, whose AppShell
      // topbar already shows a title), so the test provides one directly.
      child: const MaterialApp(home: Scaffold(body: KellyCalculatorPage())),
    ),
  );
}

void main() {
  group('KellyCalculatorPage', () {
    testWidgets('defaults to binary demo mode with no data-source toggle shown',
        (tester) async {
      final repository = _FakeKellyRepository();
      await _pump(tester, repository);

      expect(find.byKey(const Key('kellyDataSourceSelector')), findsNothing);

      await tester.tap(find.byKey(const Key('kellyCalculateButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.binaryCallCount, 1);
      expect(find.byKey(const Key('kellyResultCard')), findsOneWidget);
    });

    testWidgets(
        'continuous mode defaults to demo and calculates from manual params',
        (tester) async {
      final repository = _FakeKellyRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Trading Return'));
      await tester.pump();
      expect(find.byKey(const Key('kellyDataSourceSelector')), findsOneWidget);

      await tester.tap(find.byKey(const Key('kellyCalculateButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.continuousCallCount, 1);
      expect(repository.historicalCallCount, 0);
      expect(find.byKey(const Key('kellyResultCard')), findsOneWidget);
    });

    testWidgets(
        'continuous + real mode reveals selector and calculates from historical data',
        (tester) async {
      final repository = _FakeKellyRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Trading Return'));
      await tester.pump();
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

      await tester.ensureVisible(find.byKey(const Key('kellyCalculateButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('kellyCalculateButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastHistoricalSymbol, 'MSFT');
      expect(repository.continuousCallCount, 0);
      expect(
          find.byKey(const Key('kellyHistoricalResultCard')), findsOneWidget);
    });

    testWidgets('switching back to binary resets to demo and hides the toggle',
        (tester) async {
      final repository = _FakeKellyRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Trading Return'));
      await tester.pump();
      await tester.tap(find.text('Real (historical)'));
      await tester.pump();

      await tester.tap(find.text('Binary Bet'));
      await tester.pump();

      expect(find.byKey(const Key('kellyDataSourceSelector')), findsNothing);
      expect(find.byKey(const Key('historicalDataSelectorSymbolField')),
          findsNothing);
    });

    testWidgets(
        'real mode shows backend unavailable reason, not a fabricated result',
        (tester) async {
      final repository = _FakeKellyRepository(
        unavailableReason:
            'Only 1 historical observation(s) available for MSFT.',
      );
      await _pump(tester, repository);

      await tester.tap(find.text('Trading Return'));
      await tester.pump();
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

      await tester.ensureVisible(find.byKey(const Key('kellyCalculateButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('kellyCalculateButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('kellyErrorMessage')), findsOneWidget);
      expect(
        find.textContaining(
            'Only 1 historical observation(s) available for MSFT.'),
        findsOneWidget,
      );
    });
  });
}
