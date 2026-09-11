// Widget tests: ReportsPage
//
// Memverifikasi state machine (initial/loading/success/empty/error),
// rendering summary/performance/risk/allocation/holdings/transactions,
// refresh, dan period selector -- menggunakan fake repository (tanpa
// jaringan sungguhan), mengikuti pola yang sama dengan
// test/features/news/news_page_test.dart.

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/reports/data/reports_repository.dart';
import 'package:quantedge_app/features/reports/domain/portfolio_report.dart';
import 'package:quantedge_app/features/reports/presentation/pages/reports_page.dart';
import 'package:quantedge_app/features/reports/presentation/providers/reports_provider.dart';
import 'package:quantedge_app/features/risk_analytics/domain/stress_test_result.dart';

class _FakeReportsRepository extends ReportsRepository {
  _FakeReportsRepository({
    this.report,
    this.shouldThrow = false,
    this.neverResolve = false,
  }) : super(Dio());

  final PortfolioReport? report;
  final bool shouldThrow;
  final bool neverResolve;

  DateTime? lastStart;
  DateTime? lastEnd;
  int callCount = 0;

  @override
  Future<PortfolioReport> getPortfolioReport(
      {DateTime? start, DateTime? end}) async {
    callCount++;
    lastStart = start;
    lastEnd = end;

    if (neverResolve) {
      return Completer<PortfolioReport>().future;
    }
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return report ?? _emptyReport();
  }
}

PortfolioReport _emptyReport() {
  return PortfolioReport(
    period: const ReportPeriod(
        startDate: null, endDate: null, label: 'Since Inception'),
    summary: const ReportSummary(
      portfolioValue: 0,
      totalInvested: 0,
      cashBalance: null,
      unrealizedPnl: 0,
      realizedPnl: null,
      totalPnl: 0,
      totalReturnPercent: 0,
      numberOfHoldings: 0,
      dataComplete: true,
    ),
    performance: const ReportPerformance(
      totalReturnPercent: 0,
      cumulativeReturnPercent: 0,
      periodReturnAvailable: false,
      note: 'note',
    ),
    risk: const ReportRisk(
      volatility: null,
      sharpeRatio: null,
      valueAtRisk95: null,
      stressTests: [],
      unavailableNote: 'unavailable',
    ),
    quant: const ReportQuant(
      beta: null,
      alpha: null,
      sharpeRatio: null,
      famaFrenchAvailable: false,
      kellyFraction: null,
      unavailableNote: 'unavailable',
    ),
    allocation: const [],
    holdings: const [],
    transactions: const [],
    generatedAt: DateTime.now(),
  );
}

PortfolioReport _sampleReport({bool dataComplete = true}) {
  return PortfolioReport(
    period: const ReportPeriod(
        startDate: null, endDate: null, label: 'Since Inception'),
    summary: ReportSummary(
      portfolioValue: 1500,
      totalInvested: 1000,
      cashBalance: null,
      unrealizedPnl: 500,
      realizedPnl: null,
      totalPnl: 500,
      totalReturnPercent: 50,
      numberOfHoldings: 1,
      dataComplete: dataComplete,
    ),
    performance: const ReportPerformance(
      totalReturnPercent: 50,
      cumulativeReturnPercent: 50,
      periodReturnAvailable: false,
      note: 'Return dihitung sejak awal kepemilikan.',
    ),
    risk: const ReportRisk(
      volatility: null,
      sharpeRatio: null,
      valueAtRisk95: null,
      stressTests: [
        StressTestResult(
          scenario: '2008 Crash',
          priceShockPercent: -40,
          portfolioValueBefore: 1500,
          portfolioValueAfter: 900,
          absoluteLoss: 600,
          percentLoss: -40,
        ),
      ],
      unavailableNote: 'Volatility tidak tersedia.',
    ),
    quant: const ReportQuant(
      beta: null,
      alpha: null,
      sharpeRatio: null,
      famaFrenchAvailable: false,
      kellyFraction: null,
      unavailableNote: 'Beta/Alpha/Sharpe/Kelly tidak tersedia.',
    ),
    allocation: const [
      ReportAllocationItem(symbol: 'AAPL', value: 1500, weightPercent: 100),
    ],
    holdings: [
      ReportHoldingItem(
        symbol: 'AAPL',
        quantity: 10,
        averageCost: 100,
        currentPrice: 150,
        marketValue: 1500,
        unrealizedPnl: 500,
        weightPercent: 100,
        priceAvailable: true,
      ),
    ],
    transactions: const [],
    generatedAt: DateTime.now(),
  );
}

Future<void> _pumpPage(
    WidgetTester tester, ReportsRepository repository) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [reportsRepositoryProvider.overrideWithValue(repository)],
      // ReportsPage no longer renders its own Scaffold/AppBar (redesign
      // -- AppShell's topbar already shows the page title, same as
      // Dashboard/Portfolio/Watchlist/Backtesting/Research), so the
      // test provides one directly.
      child: const MaterialApp(home: Scaffold(body: ReportsPage())),
    ),
  );
}

void main() {
  group('ReportsPage', () {
    testWidgets('loading state shows a progress indicator', (tester) async {
      final repository = _FakeReportsRepository(neverResolve: true);

      await _pumpPage(tester, repository);
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsOneWidget);
    });

    testWidgets('successful state renders summary, performance, and allocation',
        (tester) async {
      final repository = _FakeReportsRepository(report: _sampleReport());

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('\$1500.00'), findsOneWidget);
      expect(find.textContaining('50.00%'), findsWidgets);

      for (var i = 0; i < 4; i++) {
        await tester.drag(
            find.byKey(const Key('reportsListView')), const Offset(0, -300));
        await tester.pump();
      }
      expect(find.text('AAPL'), findsWidgets);
    });

    testWidgets('holdings table renders holding rows', (tester) async {
      final repository = _FakeReportsRepository(report: _sampleReport());

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();
      for (var i = 0; i < 6; i++) {
        await tester.drag(
            find.byKey(const Key('reportsListView')), const Offset(0, -300));
        await tester.pump();
      }

      expect(find.byType(DataTable), findsWidgets);
      expect(find.text('10.0000'), findsOneWidget);
    });

    testWidgets('risk section shows unavailable metrics as N/A',
        (tester) async {
      final repository = _FakeReportsRepository(report: _sampleReport());

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();
      await tester.drag(
          find.byKey(const Key('reportsListView')), const Offset(0, -600));
      await tester.pump();

      expect(find.text('N/A'), findsWidgets);
      expect(find.text('2008 Crash'), findsOneWidget);
    });

    testWidgets('transactions section shows not-tracked message when empty',
        (tester) async {
      final repository = _FakeReportsRepository(report: _sampleReport());

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();
      for (var i = 0; i < 8; i++) {
        await tester.drag(
            find.byKey(const Key('reportsListView')), const Offset(0, -300));
        await tester.pump();
      }

      expect(
        find.text('Transaction history is not currently tracked by QuantEdge.'),
        findsOneWidget,
      );
    });

    testWidgets('empty state shows empty message, not an error',
        (tester) async {
      final repository = _FakeReportsRepository(report: _emptyReport());

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(
        find.textContaining('No report data available'),
        findsOneWidget,
      );
      expect(find.text('Unable to load report.'), findsNothing);
    });

    testWidgets('error state shows retry button and retry re-fetches',
        (tester) async {
      final repository = _FakeReportsRepository(shouldThrow: true);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('Unable to load report.'), findsOneWidget);
      expect(find.widgetWithText(FilledButton, 'Retry'), findsOneWidget);

      final callCountBeforeRetry = repository.callCount;
      await tester.tap(find.widgetWithText(FilledButton, 'Retry'));
      await tester.pump();
      await tester.pump();

      expect(repository.callCount, callCountBeforeRetry + 1);
    });

    testWidgets('refresh button re-fetches the report', (tester) async {
      final repository = _FakeReportsRepository(report: _sampleReport());

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      final callCountBefore = repository.callCount;
      await tester.tap(find.byKey(const Key('reportsRefreshButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.callCount, callCountBefore + 1);
    });

    testWidgets('data-incomplete warning is shown when prices are missing',
        (tester) async {
      final repository =
          _FakeReportsRepository(report: _sampleReport(dataComplete: false));

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(
        find.textContaining('Some prices are currently unavailable'),
        findsOneWidget,
      );
    });

    testWidgets(
        'summary shows number of holdings and N/A for unavailable fields', (
      tester,
    ) async {
      final repository = _FakeReportsRepository(report: _sampleReport());

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('1'), findsOneWidget);
      expect(find.text('N/A'), findsWidgets);
    });

    testWidgets('quant analytics section shows unavailable metrics as N/A',
        (tester) async {
      final repository = _FakeReportsRepository(report: _sampleReport());

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();
      for (var i = 0; i < 3; i++) {
        await tester.drag(
            find.byKey(const Key('reportsListView')), const Offset(0, -300));
        await tester.pump();
      }

      expect(find.text('Quant Analytics'), findsOneWidget);
      expect(
          find.text('Beta/Alpha/Sharpe/Kelly tidak tersedia.'), findsOneWidget);
    });
  });
}
