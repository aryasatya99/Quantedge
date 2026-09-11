// Widget tests: OptimizerTab (POST /portfolio-theory/optimize, .../optimize/historical)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/portfolio_theory/data/portfolio_theory_repository.dart';
import 'package:quantedge_app/features/portfolio_theory/domain/black_litterman_result.dart';
import 'package:quantedge_app/features/portfolio_theory/domain/optimized_portfolio.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/providers/portfolio_theory_provider.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/widgets/optimizer_tab.dart';

class _FakeRepository extends PortfolioTheoryRepository {
  _FakeRepository({this.unavailableReason, this.failAfterFirstCallWith})
      : super(Dio());

  final String? unavailableReason;
  // Milestone 16 -- kalau di-set, panggilan HISTORICAL KEDUA dan
  // seterusnya melempar exception ini (dipakai untuk menguji bahwa
  // hasil sukses PERTAMA tidak tetap tampil setelah re-run gagal).
  final Object? failAfterFirstCallWith;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  List<String>? lastSymbols;
  String? lastOptimizationType;
  int blDemoCallCount = 0;
  int blHistoricalCallCount = 0;
  List<double>? lastEquilibriumWeights;
  List<BlackLittermanView>? lastViews;

  static const _blResult = BlackLittermanResult(
    symbols: ['A', 'B'],
    equilibriumWeights: [0.5, 0.5],
    equilibriumReturns: [0.05, 0.05],
    posteriorReturns: [0.08, 0.05],
    riskAversion: 2.5,
    tau: 0.05,
    views: [BlackLittermanView(symbol: 'A', viewReturn: 0.1, confidence: 0.7)],
    weights: [0.65, 0.35],
    expectedReturn: 0.065,
    volatility: 0.11,
    sharpeRatio: 0.41,
  );

  static const _result = OptimizedPortfolio(
    weights: [0.6, 0.4],
    expectedReturn: 0.08,
    volatility: 0.15,
    sharpeRatio: 0.4,
  );

  static const _riskParityResult = OptimizedPortfolio(
    weights: [0.5, 0.3, 0.2],
    expectedReturn: 0.06,
    volatility: 0.10,
    sharpeRatio: 0.4,
    riskContributions: [0.0333, 0.0333, 0.0334],
    normalizedRiskContributions: [0.333, 0.333, 0.334],
  );

  @override
  Future<OptimizedPortfolio> optimizePortfolio({
    required List<List<double>> returnsMatrix,
    required String optimizationType,
    double riskFreeRate = 0.02,
  }) async {
    demoCallCount++;
    lastOptimizationType = optimizationType;
    if (optimizationType == 'risk_parity') {
      return _riskParityResult;
    }
    return const OptimizedPortfolio(
      weights: [0.3, 0.3, 0.4],
      expectedReturn: 0.07,
      volatility: 0.12,
      sharpeRatio: 0.5,
    );
  }

  @override
  Future<OptimizedPortfolio> optimizePortfolioFromHistoricalData({
    required List<String> symbols,
    required DateTime startDate,
    required DateTime endDate,
    required String optimizationType,
    double riskFreeRate = 0.02,
  }) async {
    historicalCallCount++;
    lastSymbols = symbols;
    if (historicalCallCount > 1 && failAfterFirstCallWith != null) {
      throw failAfterFirstCallWith!;
    }
    if (unavailableReason != null) {
      throw PortfolioTheoryDataUnavailableException(unavailableReason!);
    }
    return _result;
  }

  @override
  Future<BlackLittermanResult> runBlackLitterman({
    required List<String> symbols,
    required List<List<double>> returnsMatrix,
    required List<double> equilibriumWeights,
    List<BlackLittermanView> views = const [],
    double riskAversion = 2.5,
    double tau = 0.05,
    String optimizationType = 'max_sharpe',
    double riskFreeRate = 0.02,
  }) async {
    blDemoCallCount++;
    lastEquilibriumWeights = equilibriumWeights;
    lastViews = views;
    return _blResult;
  }

  @override
  Future<BlackLittermanResult> runBlackLittermanFromHistoricalData({
    required List<String> symbols,
    required DateTime startDate,
    required DateTime endDate,
    required List<double> equilibriumWeights,
    List<BlackLittermanView> views = const [],
    double riskAversion = 2.5,
    double tau = 0.05,
    String optimizationType = 'max_sharpe',
    double riskFreeRate = 0.02,
  }) async {
    blHistoricalCallCount++;
    lastSymbols = symbols;
    lastEquilibriumWeights = equilibriumWeights;
    lastViews = views;
    if (blHistoricalCallCount > 1 && failAfterFirstCallWith != null) {
      throw failAfterFirstCallWith!;
    }
    if (unavailableReason != null) {
      throw PortfolioTheoryDataUnavailableException(unavailableReason!);
    }
    return _blResult;
  }
}

Future<void> _pump(
    WidgetTester tester, PortfolioTheoryRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        portfolioTheoryRepositoryProvider.overrideWithValue(repository)
      ],
      child: const MaterialApp(home: Scaffold(body: OptimizerTab())),
    ),
  );
}

void main() {
  group('OptimizerTab', () {
    testWidgets('defaults to demo mode and optimizes synthetic data',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.demoCallCount, 1);
      expect(repository.historicalCallCount, 0);
      expect(find.byKey(const Key('optimizerResultCard')), findsOneWidget);
    });

    testWidgets(
        'real mode reveals multi-symbol selector and optimizes historical data',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      expect(find.byKey(const Key('multiSymbolField_0')), findsOneWidget);
      expect(find.byKey(const Key('multiSymbolField_1')), findsOneWidget);

      await tester.tap(find.byKey(const Key('multiSymbolStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('multiSymbolEndDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastSymbols, ['AAPL', 'MSFT']);
      expect(repository.demoCallCount, 0);
      expect(find.byKey(const Key('optimizerResultCard')), findsOneWidget);
    });

    testWidgets('can add and remove symbol fields', (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();

      await tester.tap(find.byKey(const Key('multiSymbolAddButton')));
      await tester.pump();
      expect(find.byKey(const Key('multiSymbolField_2')), findsOneWidget);

      await tester.tap(find.byKey(const Key('multiSymbolRemoveButton_2')));
      await tester.pump();
      expect(find.byKey(const Key('multiSymbolField_2')), findsNothing);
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

      await tester.ensureVisible(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('optimizerErrorMessage')), findsOneWidget);
      expect(
        find.textContaining(
            'AAPL: Only 1 historical observation(s) available.'),
        findsOneWidget,
      );
    });

    testWidgets(
        'Milestone 16: a failed re-run clears the previous successful result (no stale display)',
        (tester) async {
      final repository = _FakeRepository(
        failAfterFirstCallWith:
            Exception('max_sharpe infeasible for this symbol/date range'),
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

      await tester.ensureVisible(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.pump();
      expect(find.byKey(const Key('optimizerResultCard')), findsOneWidget);

      // Second run fails (e.g. max_sharpe infeasible) -- the stale
      // successful result from the first run must NOT remain visible.
      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('optimizerErrorMessage')), findsOneWidget);
      expect(find.byKey(const Key('optimizerResultCard')), findsNothing);
    });

    testWidgets(
        'Milestone 17: risk parity selector runs optimization and renders risk contributions',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Risk Parity'));
      await tester.pump();
      expect(find.textContaining('Risk Parity mencari bobot'), findsOneWidget);

      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.lastOptimizationType, 'risk_parity');
      expect(find.byKey(const Key('optimizerResultCard')), findsOneWidget);
      expect(find.text('Risk Contribution'), findsOneWidget);
      expect(find.textContaining('33.3%'), findsWidgets);
    });

    testWidgets(
        'min variance / max sharpe results do not render a risk contribution section',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('optimizerResultCard')), findsOneWidget);
      expect(find.text('Risk Contribution'), findsNothing);
    });

    testWidgets(
        'Milestone 18: Black-Litterman demo mode runs with equilibrium weights and a view',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Black-Litterman'));
      await tester.pump();
      expect(find.byKey(const Key('optimizerEquilibriumWeightsField')),
          findsOneWidget);

      await tester.tap(find.byKey(const Key('optimizerAddViewButton')));
      await tester.pump();
      await tester.enterText(
          find.byKey(const Key('optimizerViewSymbolField_0')), 'A');
      await tester.enterText(
          find.byKey(const Key('optimizerViewReturnField_0')), '0.12');
      await tester.enterText(
          find.byKey(const Key('optimizerViewConfidenceField_0')), '0.8');

      await tester.ensureVisible(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.blDemoCallCount, 1);
      expect(repository.lastViews, hasLength(1));
      expect(repository.lastViews!.first.symbol, 'A');
      expect(find.byKey(const Key('optimizerBlResultCard')), findsOneWidget);
      expect(find.textContaining('->'), findsWidgets);
    });

    testWidgets(
        'Black-Litterman real mode runs historical and shows unavailable reason on failure',
        (tester) async {
      final repository =
          _FakeRepository(unavailableReason: 'AAPL: no historical data.');
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      await tester.tap(find.text('Black-Litterman'));
      await tester.pump();

      await tester.tap(find.byKey(const Key('multiSymbolStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('multiSymbolEndDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.blHistoricalCallCount, 1);
      expect(find.byKey(const Key('optimizerErrorMessage')), findsOneWidget);
      expect(find.textContaining('AAPL: no historical data.'), findsOneWidget);
      expect(find.byKey(const Key('optimizerBlResultCard')), findsNothing);
    });

    testWidgets(
        'Black-Litterman invalid equilibrium weights shows validation snackbar, no call',
        (tester) async {
      final repository = _FakeRepository();
      await _pump(tester, repository);

      await tester.tap(find.text('Black-Litterman'));
      await tester.pump();
      await tester.enterText(
        find.byKey(const Key('optimizerEquilibriumWeightsField')),
        'not,numbers',
      );
      await tester.ensureVisible(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();

      expect(find.byType(SnackBar), findsOneWidget);
      expect(repository.blDemoCallCount, 0);
    });

    testWidgets(
        'Black-Litterman failed re-run (real mode) clears the previous successful result',
        (tester) async {
      final repository = _FakeRepository(
        failAfterFirstCallWith:
            Exception('black-litterman posterior calculation failed'),
      );
      await _pump(tester, repository);

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      await tester.tap(find.text('Black-Litterman'));
      await tester.pump();
      await tester.tap(find.byKey(const Key('multiSymbolStartDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('multiSymbolEndDateButton')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.pump();
      expect(find.byKey(const Key('optimizerBlResultCard')), findsOneWidget);

      // Second run fails -- the stale successful result must NOT remain.
      await tester.tap(find.byKey(const Key('optimizerRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('optimizerErrorMessage')), findsOneWidget);
      expect(find.byKey(const Key('optimizerBlResultCard')), findsNothing);
    });
  });
}
