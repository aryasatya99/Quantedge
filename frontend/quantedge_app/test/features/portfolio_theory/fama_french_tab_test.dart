// Widget tests: FamaFrenchTab (POST /fama-french/estimate, POST /fama-french/estimate/historical)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/portfolio_theory/data/portfolio_theory_repository.dart';
import 'package:quantedge_app/features/portfolio_theory/domain/fama_french_result.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/providers/portfolio_theory_provider.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/widgets/fama_french_tab.dart';

class _FakeRepository extends PortfolioTheoryRepository {
  _FakeRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  String? lastAssetSymbol;
  String? lastMarketSymbol;
  List<double>? lastSmb;
  List<double>? lastHml;

  static const _result = FamaFrenchResult(
    alpha: 0.0001,
    betaMarket: 1.05,
    betaSmb: 0.2,
    betaHml: -0.15,
    residuals: [0.001, -0.002],
    predictedReturns: [0.01, 0.02],
    rSquared: 0.8,
    adjustedRSquared: 0.78,
  );

  @override
  Future<FamaFrenchResult> estimateFamaFrench({
    required List<double> assetExcessReturns,
    required List<double> marketExcessReturns,
    required List<double> smbReturns,
    required List<double> hmlReturns,
  }) async {
    demoCallCount++;
    lastSmb = smbReturns;
    lastHml = hmlReturns;
    return _result;
  }

  @override
  Future<FamaFrenchResult> estimateFamaFrenchFromHistoricalData({
    required String assetSymbol,
    required String marketSymbol,
    required DateTime startDate,
    required DateTime endDate,
    double riskFreeRate = 0.02,
    List<double>? smbReturns,
    List<double>? hmlReturns,
  }) async {
    historicalCallCount++;
    lastAssetSymbol = assetSymbol;
    lastMarketSymbol = marketSymbol;
    lastSmb = smbReturns;
    lastHml = hmlReturns;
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
      child: const MaterialApp(home: Scaffold(body: FamaFrenchTab())),
    ),
  );
}

void main() {
  group('FamaFrenchTab', () {
    testWidgets('defaults to demo mode and estimates synthetic data',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('famaFrenchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.demoCallCount, 1);
      expect(repository.historicalCallCount, 0);
      expect(find.byKey(const Key('famaFrenchResultCard')), findsOneWidget);
    });

    testWidgets(
        'real mode reveals selector + market symbol field and estimates with manual SMB/HML',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      expect(find.byKey(const Key('historicalDataSelectorSymbolField')),
          findsOneWidget);
      expect(
          find.byKey(const Key('famaFrenchMarketSymbolField')), findsOneWidget);

      await tester.enterText(
          find.byKey(const Key('historicalDataSelectorSymbolField')), 'MSFT');
      await tester.enterText(
          find.byKey(const Key('famaFrenchMarketSymbolField')), 'SPY');
      await tester.enterText(
          find.byKey(const Key('famaFrenchSmbField')), '0.001,-0.002,0.003');
      await tester.enterText(
          find.byKey(const Key('famaFrenchHmlField')), '-0.001,0.0,0.002');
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

      await tester.ensureVisible(find.byKey(const Key('famaFrenchRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('famaFrenchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastAssetSymbol, 'MSFT');
      expect(repository.lastMarketSymbol, 'SPY');
      expect(repository.lastSmb, [0.001, -0.002, 0.003]);
      expect(repository.lastHml, [-0.001, 0.0, 0.002]);
      expect(repository.demoCallCount, 0);
      expect(find.byKey(const Key('famaFrenchResultCard')), findsOneWidget);
    });

    testWidgets(
        'real mode shows backend unavailable reason, not a fabricated result',
        (tester) async {
      final repository = _FakeRepository(
        unavailableReason:
            'SMB/HML returns must be supplied for Fama-French estimation.',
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

      await tester.ensureVisible(find.byKey(const Key('famaFrenchRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('famaFrenchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('famaFrenchErrorMessage')), findsOneWidget);
      expect(
        find.textContaining(
            'SMB/HML returns must be supplied for Fama-French estimation.'),
        findsOneWidget,
      );
      expect(find.byKey(const Key('famaFrenchResultCard')), findsNothing);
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
      await tester.ensureVisible(find.byKey(const Key('famaFrenchRunButton')));
      await tester.tap(find.byKey(const Key('famaFrenchRunButton')));
      await tester.pump();

      expect(find.byType(SnackBar), findsOneWidget);
      expect(repository.historicalCallCount, 0);
    });
  });
}
