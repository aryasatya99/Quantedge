// Widget tests: ResearchPage
//
// Memverifikasi state machine (initial/loading/success/error), section
// yang "not requested" (factor/ML tanpa input) ditandai eksplisit
// (BUKAN angka yang dikarang), dan retry -- menggunakan fake
// repository (tanpa jaringan sungguhan).

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/research/data/research_repository.dart';
import 'package:quantedge_app/features/research/domain/research_result.dart';
import 'package:quantedge_app/features/research/presentation/pages/research_page.dart';
import 'package:quantedge_app/features/research/presentation/providers/research_provider.dart';

class _FakeResearchRepository extends ResearchRepository {
  _FakeResearchRepository({
    this.result,
    this.shouldThrow = false,
    this.neverResolve = false,
    this.unavailableReason,
  }) : super(Dio());

  final ResearchAnalysisResult? result;
  final bool shouldThrow;
  final bool neverResolve;
  final String? unavailableReason;

  int callCount = 0;
  int historicalCallCount = 0;
  String? lastHistoricalSymbol;
  String? lastBenchmarkSymbol;

  @override
  Future<ResearchAnalysisResult> analyze({
    required List<double> prices,
    required int shortWindow,
    required int longWindow,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    bool includeTrades = false,
    bool includeRisk = true,
    double varConfidenceLevel = 0.95,
    Map<String, List<double>>? factorReturns,
    List<List<double>>? mlFeatures,
    int mlTrainingWindow = 252,
    int mlPredictionHorizon = 1,
    int mlRetrainEvery = 20,
    int? mlMinTrainingObservations,
    String mlWindowMode = 'rolling',
    double mlThreshold = 0.0,
  }) async {
    callCount++;
    if (neverResolve) {
      return Completer<ResearchAnalysisResult>().future;
    }
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return result ?? _defaultResult();
  }

  @override
  Future<ResearchAnalysisResult> analyzeFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    required int shortWindow,
    required int longWindow,
    double initialCapital = 10000.0,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    bool includeTrades = false,
    bool includeRisk = true,
    double varConfidenceLevel = 0.95,
    String? benchmarkSymbol,
    double riskFreeRate = 0.02,
  }) async {
    historicalCallCount++;
    lastHistoricalSymbol = symbol;
    lastBenchmarkSymbol = benchmarkSymbol;
    if (unavailableReason != null) {
      throw ResearchDataUnavailableException(unavailableReason!);
    }
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return result ?? _defaultResult();
  }
}

ResearchAnalysisResult _defaultResult({ResearchFactorSection? factor}) {
  return ResearchAnalysisResult(
    backtest: const ResearchBacktestSection(
      totalReturn: 0.1234,
      annualizedReturn: 0.15,
      annualizedVolatility: 0.2,
      sharpeRatio: 0.75,
      sortinoRatio: 0.85,
      calmarRatio: 1.9,
      maxDrawdown: 0.08,
      numTrades: 6,
      winRate: 0.5,
      equityCurve: [10000, 10100, 10250, 11234],
    ),
    risk: const ResearchRiskSection(
      historicalVar: 0.02,
      parametricVar: 0.019,
      conditionalVar: 0.03,
    ),
    factor: factor,
    mlComparison: null,
    insights: const ['Strategy achieved a positive total return of 12.34%.'],
  );
}

Future<void> _pumpPage(
    WidgetTester tester, ResearchRepository repository) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [researchRepositoryProvider.overrideWithValue(repository)],
      // ResearchPage no longer renders its own Scaffold/AppBar (redesign
      // -- AppShell's topbar already shows the page title, same as
      // Dashboard/Portfolio/Watchlist/Backtesting/Factor Model), so the
      // test provides one directly.
      child: const MaterialApp(home: Scaffold(body: ResearchPage())),
    ),
  );
}

void main() {
  group('ResearchPage', () {
    testWidgets('initial state shows the configuration form and no results',
        (tester) async {
      final repository = _FakeResearchRepository();

      await _pumpPage(tester, repository);
      await tester.pump();

      expect(find.byKey(const Key('researchRunButton')), findsOneWidget);
      expect(find.byKey(const Key('researchResultColumn')), findsNothing);
    });

    testWidgets(
        'loading state shows a progress indicator after running analysis',
        (tester) async {
      final repository = _FakeResearchRepository(neverResolve: true);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.tap(find.byKey(const Key('researchRunButton')));
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsWidgets);
    });

    testWidgets('successful state renders performance, risk, and insights',
        (tester) async {
      final repository = _FakeResearchRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.tap(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('researchResultColumn')), findsOneWidget);
      expect(find.textContaining('12.34%'), findsWidgets);
      expect(find.byKey(const Key('researchInsightsCard')), findsOneWidget);
      expect(find.textContaining('positive total return'), findsOneWidget);
      expect(find.text('Sortino Ratio'), findsOneWidget);
      expect(find.text('Calmar Ratio'), findsOneWidget);
      expect(find.textContaining('0.850'), findsOneWidget); // sortinoRatio
      expect(find.textContaining('1.900'), findsOneWidget); // calmarRatio
    });

    testWidgets(
        'factor section not requested shows explicit reason, not fabricated numbers',
        (tester) async {
      final repository = _FakeResearchRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.tap(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(
        find.textContaining('not requested for this run'),
        findsWidgets,
      );
    });

    testWidgets('factor section present renders alpha and factor loadings',
        (tester) async {
      final repository = _FakeResearchRepository(
        result: _defaultResult(
          factor: const ResearchFactorSection(
            alpha: 0.001,
            factorLoadings: {'MKT': 1.05},
            rSquared: 0.42,
            adjustedRSquared: 0.40,
          ),
        ),
      );

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.tap(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.text('MKT Beta'), findsOneWidget);
      expect(find.textContaining('0.420'), findsOneWidget);
    });

    testWidgets('error state shows retry button and retry re-runs analysis',
        (tester) async {
      final repository = _FakeResearchRepository(shouldThrow: true);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.tap(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('researchErrorMessage')), findsOneWidget);
      expect(find.widgetWithText(FilledButton, 'Retry'), findsOneWidget);

      final callCountBeforeRetry = repository.callCount;
      await tester.ensureVisible(find.widgetWithText(FilledButton, 'Retry'));
      await tester.pump();
      await tester.tap(find.widgetWithText(FilledButton, 'Retry'));
      await tester.pump();
      await tester.pump();

      expect(repository.callCount, callCountBeforeRetry + 1);
    });

    testWidgets(
        'unchecking include risk sends includeRisk=false and omits risk section',
        (tester) async {
      final repository = _FakeResearchRepository(
        result: ResearchAnalysisResult(
          backtest: _defaultResult().backtest,
          risk: null,
          factor: null,
          mlComparison: null,
          insights: const [],
        ),
      );

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.tap(find.byKey(const Key('researchIncludeRiskCheckbox')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(
        find.textContaining('Risk analysis was not requested for this run.'),
        findsOneWidget,
      );
    });

    testWidgets(
        'real data source shows symbol/date selector and runs historical analysis',
        (tester) async {
      final repository = _FakeResearchRepository();

      await _pumpPage(tester, repository);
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

      await tester.ensureVisible(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastHistoricalSymbol, 'MSFT');
      expect(repository.callCount, 0);
      expect(find.byKey(const Key('researchResultColumn')), findsOneWidget);
    });

    testWidgets(
        'benchmark symbol field is forwarded and section renders when present',
        (tester) async {
      final repository = _FakeResearchRepository(
        result: ResearchAnalysisResult(
          backtest: _defaultResult().backtest,
          risk: _defaultResult().risk,
          benchmark: const ResearchBenchmarkSection(
            beta: 1.15,
            expectedReturn: 0.09,
            alpha: 0.004,
          ),
          factor: null,
          mlComparison: null,
          insights: const [],
        ),
      );

      await _pumpPage(tester, repository);
      await tester.pump();

      await tester.tap(find.text('Real (historical)'));
      await tester.pump();
      await tester.enterText(
        find.byKey(const Key('historicalDataSelectorSymbolField')),
        'MSFT',
      );
      await tester.enterText(
          find.byKey(const Key('researchBenchmarkSymbolField')), 'SPY');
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

      await tester.ensureVisible(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.lastBenchmarkSymbol, 'SPY');
      expect(find.text('Beta'), findsOneWidget);
      expect(find.textContaining('1.1500'), findsOneWidget);
    });

    testWidgets(
        'benchmark section not requested shows explicit reason by default',
        (tester) async {
      final repository = _FakeResearchRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.tap(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(
        find.textContaining('Benchmark CAPM was not requested for this run'),
        findsOneWidget,
      );
    });

    testWidgets(
        'real data source shows backend reason when historical data is unavailable',
        (tester) async {
      final repository = _FakeResearchRepository(
        unavailableReason:
            'Only 10 historical observation(s) available for MSFT.',
      );

      await _pumpPage(tester, repository);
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

      await tester.ensureVisible(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('researchRunButton')));
      await tester.pump();
      await tester.pump();

      expect(
        find.textContaining(
            'Only 10 historical observation(s) available for MSFT.'),
        findsOneWidget,
      );
    });
  });
}
