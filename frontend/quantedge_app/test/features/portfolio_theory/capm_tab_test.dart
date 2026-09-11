// Widget tests: CapmTab (POST /portfolio-theory/capm, POST /portfolio-theory/capm/historical)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/portfolio_theory/data/portfolio_theory_repository.dart';
import 'package:quantedge_app/features/portfolio_theory/domain/capm_result.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/providers/portfolio_theory_provider.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/widgets/capm_tab.dart';

class _FakeRepository extends PortfolioTheoryRepository {
  _FakeRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  String? lastAssetSymbol;
  String? lastMarketSymbol;

  static const _result =
      CapmResult(beta: 1.1, expectedReturn: 0.09, alpha: 0.002);

  @override
  Future<CapmResult> analyzeCapm({
    required List<double> assetReturns,
    required List<double> marketReturns,
    double riskFreeRate = 0.02,
  }) async {
    demoCallCount++;
    return _result;
  }

  @override
  Future<CapmResult> analyzeCapmFromHistoricalData({
    required String assetSymbol,
    required String marketSymbol,
    required DateTime startDate,
    required DateTime endDate,
    double riskFreeRate = 0.02,
  }) async {
    historicalCallCount++;
    lastAssetSymbol = assetSymbol;
    lastMarketSymbol = marketSymbol;
    if (unavailableReason != null) {
      throw PortfolioTheoryDataUnavailableException(unavailableReason!);
    }
    return _result;
  }
}

Future<void> _pump(
    WidgetTester tester, PortfolioTheoryRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        portfolioTheoryRepositoryProvider.overrideWithValue(repository)
      ],
      child: const MaterialApp(home: Scaffold(body: CapmTab())),
    ),
  );
}

void main() {
  group('CapmTab', () {
    testWidgets('defaults to demo mode and analyzes synthetic data',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('capmRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.demoCallCount, 1);
      expect(repository.historicalCallCount, 0);
      expect(find.byKey(const Key('capmResultCard')), findsOneWidget);
    });

    testWidgets(
        'real mode reveals selector + market symbol field and analyzes historical data',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      expect(find.byKey(const Key('historicalDataSelectorSymbolField')),
          findsOneWidget);
      expect(find.byKey(const Key('capmMarketSymbolField')), findsOneWidget);

      await tester.enterText(
        find.byKey(const Key('historicalDataSelectorSymbolField')),
        'MSFT',
      );
      await tester.enterText(
          find.byKey(const Key('capmMarketSymbolField')), 'SPY');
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

      await tester.ensureVisible(find.byKey(const Key('capmRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('capmRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastAssetSymbol, 'MSFT');
      expect(repository.lastMarketSymbol, 'SPY');
      expect(repository.demoCallCount, 0);
      expect(find.byKey(const Key('capmResultCard')), findsOneWidget);
    });

    testWidgets(
        'real mode shows backend unavailable reason, not a fabricated result',
        (tester) async {
      final repository = _FakeRepository(
        unavailableReason:
            'Only 1 overlapping trading date(s) between MSFT and SPY.',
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

      await tester.ensureVisible(find.byKey(const Key('capmRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('capmRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('capmErrorMessage')), findsOneWidget);
      expect(
        find.textContaining(
            'Only 1 overlapping trading date(s) between MSFT and SPY.'),
        findsOneWidget,
      );
      expect(find.byKey(const Key('capmResultCard')), findsNothing);
    });

    testWidgets(
        'real mode without symbols/dates shows validation snackbar, no call',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      await tester.enterText(
          find.byKey(const Key('historicalDataSelectorSymbolField')), '');
      await tester.tap(find.byKey(const Key('capmRunButton')));
      await tester.pump();

      expect(find.byType(SnackBar), findsOneWidget);
      expect(repository.historicalCallCount, 0);
    });
  });
}
