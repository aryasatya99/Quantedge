// Widget tests: FamaFrenchFiveTab (POST /fama-french/five-factor/estimate,
// POST /fama-french/five-factor/estimate/historical)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/portfolio_theory/data/portfolio_theory_repository.dart';
import 'package:quantedge_app/features/portfolio_theory/domain/fama_french_five_result.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/providers/portfolio_theory_provider.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/widgets/fama_french_five_tab.dart';

class _FakeRepository extends PortfolioTheoryRepository {
  _FakeRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  String? lastAssetSymbol;
  String? lastMarketSymbol;

  static const _result = FamaFrenchFiveResult(
    alpha: 0.0001,
    betaMarket: 1.05,
    betaSmb: 0.2,
    betaHml: -0.15,
    betaRmw: 0.1,
    betaCma: -0.05,
    residuals: [0.001, -0.002],
    predictedReturns: [0.01, 0.02],
    rSquared: 0.8,
    adjustedRSquared: 0.78,
  );

  @override
  Future<FamaFrenchFiveResult> estimateFamaFrenchFive({
    required List<double> assetExcessReturns,
    required List<double> marketExcessReturns,
    required List<double> smbReturns,
    required List<double> hmlReturns,
    required List<double> rmwReturns,
    required List<double> cmaReturns,
  }) async {
    demoCallCount++;
    return _result;
  }

  @override
  Future<FamaFrenchFiveResult> estimateFamaFrenchFiveFromHistoricalData({
    required String assetSymbol,
    required String marketSymbol,
    required DateTime startDate,
    required DateTime endDate,
    double riskFreeRate = 0.02,
    List<double>? smbReturns,
    List<double>? hmlReturns,
    List<double>? rmwReturns,
    List<double>? cmaReturns,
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
      child: const MaterialApp(home: Scaffold(body: FamaFrenchFiveTab())),
    ),
  );
}

void main() {
  group('FamaFrenchFiveTab', () {
    testWidgets('defaults to demo mode and renders all five betas',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('famaFrenchFiveRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.demoCallCount, 1);
      expect(repository.historicalCallCount, 0);
      expect(find.byKey(const Key('famaFrenchFiveResult')), findsOneWidget);
      expect(find.text('Beta (Market)'), findsOneWidget);
      expect(find.text('Beta (SMB)'), findsOneWidget);
      expect(find.text('Beta (HML)'), findsOneWidget);
      expect(find.text('Beta (RMW)'), findsOneWidget);
      expect(find.text('Beta (CMA)'), findsOneWidget);
    });

    testWidgets(
        'real mode reveals selector + market symbol field and estimates historical data',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      expect(find.byKey(const Key('historicalDataSelectorSymbolField')),
          findsOneWidget);
      expect(find.byKey(const Key('famaFrenchFiveMarketSymbolField')),
          findsOneWidget);

      await tester.enterText(
          find.byKey(const Key('historicalDataSelectorSymbolField')), 'MSFT');
      await tester.enterText(
          find.byKey(const Key('famaFrenchFiveMarketSymbolField')), 'SPY');
      await tester.ensureVisible(
          find.byKey(const Key('historicalDataSelectorStartDateButton')));
      await tester
          .tap(find.byKey(const Key('historicalDataSelectorStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      await tester.ensureVisible(
          find.byKey(const Key('historicalDataSelectorEndDateButton')));
      await tester
          .tap(find.byKey(const Key('historicalDataSelectorEndDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester
          .ensureVisible(find.byKey(const Key('famaFrenchFiveRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('famaFrenchFiveRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastAssetSymbol, 'MSFT');
      expect(repository.lastMarketSymbol, 'SPY');
      expect(repository.demoCallCount, 0);
      expect(find.byKey(const Key('famaFrenchFiveResult')), findsOneWidget);
    });

    testWidgets(
        'real mode shows backend unavailable reason, not a fabricated result',
        (tester) async {
      final repository = _FakeRepository(
        unavailableReason:
            'RMW/CMA returns must be supplied for Fama-French 5-factor estimation.',
      );
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      await tester.enterText(
          find.byKey(const Key('historicalDataSelectorSymbolField')), 'MSFT');
      await tester.ensureVisible(
          find.byKey(const Key('historicalDataSelectorStartDateButton')));
      await tester
          .tap(find.byKey(const Key('historicalDataSelectorStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      await tester.ensureVisible(
          find.byKey(const Key('historicalDataSelectorEndDateButton')));
      await tester
          .tap(find.byKey(const Key('historicalDataSelectorEndDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester
          .ensureVisible(find.byKey(const Key('famaFrenchFiveRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('famaFrenchFiveRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('famaFrenchFiveError')), findsOneWidget);
      expect(
        find.textContaining(
            'RMW/CMA returns must be supplied for Fama-French 5-factor estimation.'),
        findsOneWidget,
      );
      expect(find.byKey(const Key('famaFrenchFiveResult')), findsNothing);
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
      await tester
          .ensureVisible(find.byKey(const Key('famaFrenchFiveRunButton')));
      await tester.tap(find.byKey(const Key('famaFrenchFiveRunButton')));
      await tester.pump();

      expect(find.byType(SnackBar), findsOneWidget);
      expect(repository.historicalCallCount, 0);
    });
  });
}
