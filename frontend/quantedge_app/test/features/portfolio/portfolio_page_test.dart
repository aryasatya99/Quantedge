// Widget tests: PortfolioPage (redesign -- matches Dashboard's dark
// fintech design system).
//
// Verifies: (1) `portfolioProvider` (raw Holding list -- add/delete)
// remains the source of truth for the page's loading/empty/error
// state and for holdings CRUD, (2) `reportsNotifierProvider` (SAME
// provider Dashboard/Reports use, no new endpoint) enriches the page
// with real value/performance/risk/allocation without ever blocking
// the holdings list, (3) unavailable analytics fields show explicit
// N/A / loading / error text -- never fabricated numbers.

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/portfolio/data/portfolio_repository.dart';
import 'package:quantedge_app/features/portfolio/domain/holding.dart';
import 'package:quantedge_app/features/portfolio/presentation/pages/portfolio_page.dart';
import 'package:quantedge_app/features/portfolio/presentation/providers/portfolio_provider.dart';
import 'package:quantedge_app/features/portfolio/presentation/widgets/portfolio_holdings_table.dart';
import 'package:quantedge_app/features/reports/data/reports_repository.dart';
import 'package:quantedge_app/features/reports/domain/portfolio_report.dart';
import 'package:quantedge_app/features/reports/presentation/providers/reports_provider.dart';
import 'package:quantedge_app/features/risk_analytics/domain/stress_test_result.dart';

class _FakePortfolioRepository extends PortfolioRepository {
  _FakePortfolioRepository(
      {List<Holding>? holdings,
      this.shouldThrow = false,
      this.neverResolve = false})
      : holdings = holdings ?? [],
        super(Dio());

  final List<Holding> holdings;
  final bool shouldThrow;
  final bool neverResolve;
  String? lastDeletedId;

  @override
  Future<List<Holding>> getHoldings() async {
    if (neverResolve) return Completer<List<Holding>>().future;
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return holdings;
  }

  @override
  Future<void> deleteHolding(String holdingId) async {
    lastDeletedId = holdingId;
    holdings.removeWhere((h) => h.id == holdingId);
  }
}

class _FakeReportsRepository extends ReportsRepository {
  _FakeReportsRepository(
      {this.report, this.shouldThrow = false, this.neverResolve = false})
      : super(Dio());

  final PortfolioReport? report;
  final bool shouldThrow;
  final bool neverResolve;

  @override
  Future<PortfolioReport> getPortfolioReport(
      {DateTime? start, DateTime? end}) async {
    if (neverResolve) return Completer<PortfolioReport>().future;
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return report ?? _sampleReport();
  }
}

const _sampleHolding = Holding(
  id: 'holding-1',
  symbol: 'AAPL',
  quantity: 100,
  averageBuyPrice: 820,
  totalCost: 82000,
);

PortfolioReport _sampleReport() {
  return PortfolioReport(
    period: const ReportPeriod(
        startDate: null, endDate: null, label: 'Since Inception'),
    summary: const ReportSummary(
      portfolioValue: 95840.22,
      totalInvested: 82000,
      cashBalance: null,
      unrealizedPnl: 13840.22,
      realizedPnl: null,
      totalPnl: 13840.22,
      totalReturnPercent: 18.42,
      numberOfHoldings: 1,
      dataComplete: true,
    ),
    performance: const ReportPerformance(
      totalReturnPercent: 18.42,
      cumulativeReturnPercent: 18.42,
      periodReturnAvailable: false,
      note:
          'Period return requires daily portfolio snapshots, which are not tracked yet.',
    ),
    risk: const ReportRisk(
      volatility: 0.124,
      sharpeRatio: 1.82,
      valueAtRisk95: -2874,
      stressTests: [
        StressTestResult(
          scenario: '2008 Crash',
          priceShockPercent: -40,
          portfolioValueBefore: 95840.22,
          portfolioValueAfter: 57504,
          absoluteLoss: 38336,
          percentLoss: -40,
        ),
      ],
      unavailableNote: 'unavailable',
    ),
    quant: const ReportQuant(
      beta: 0.84,
      alpha: 0.0042,
      sharpeRatio: 1.82,
      famaFrenchAvailable: false,
      kellyFraction: null,
      unavailableNote: 'unavailable',
    ),
    allocation: const [
      ReportAllocationItem(symbol: 'AAPL', value: 95840.22, weightPercent: 100),
    ],
    holdings: [
      ReportHoldingItem(
        symbol: 'AAPL',
        quantity: 100,
        averageCost: 820,
        currentPrice: 958.4,
        marketValue: 95840.22,
        unrealizedPnl: 13840.22,
        weightPercent: 100,
        priceAvailable: true,
      ),
    ],
    transactions: const [],
    generatedAt: DateTime.now(),
  );
}

Future<void> _pumpPortfolio(
  WidgetTester tester, {
  required PortfolioRepository portfolioRepository,
  required ReportsRepository reportsRepository,
}) async {
  // Wide viewport: the holdings table has several columns and would
  // otherwise scroll the delete action off the default 800x600 test
  // surface, making it unreachable by tester.tap().
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        portfolioRepositoryProvider.overrideWithValue(portfolioRepository),
        reportsRepositoryProvider.overrideWithValue(reportsRepository),
      ],
      child: const MaterialApp(home: Scaffold(body: PortfolioPage())),
    ),
  );
}

void main() {
  testWidgets('loading state shows a progress indicator', (tester) async {
    await _pumpPortfolio(
      tester,
      portfolioRepository: _FakePortfolioRepository(neverResolve: true),
      reportsRepository: _FakeReportsRepository(neverResolve: true),
    );
    await tester.pump();

    expect(find.byType(CircularProgressIndicator), findsWidgets);
  });

  testWidgets('empty state shows Add Holding prompt when there are no holdings',
      (tester) async {
    await _pumpPortfolio(
      tester,
      portfolioRepository: _FakePortfolioRepository(holdings: []),
      reportsRepository: _FakeReportsRepository(neverResolve: true),
    );
    await tester.pump();
    await tester.pump();

    expect(find.text('You don\'t have any holdings yet'), findsOneWidget);
    expect(find.byKey(const Key('portfolioEmptyAddHoldingButton')),
        findsOneWidget);
  });

  testWidgets('error state shows retry button', (tester) async {
    await _pumpPortfolio(
      tester,
      portfolioRepository: _FakePortfolioRepository(shouldThrow: true),
      reportsRepository: _FakeReportsRepository(neverResolve: true),
    );
    await tester.pump();
    await tester.pump();

    expect(find.byKey(const Key('portfolioRetryButton')), findsOneWidget);
  });

  testWidgets(
      'success state renders KPI cards and holdings table with real values',
      (tester) async {
    await _pumpPortfolio(
      tester,
      portfolioRepository: _FakePortfolioRepository(holdings: [_sampleHolding]),
      reportsRepository: _FakeReportsRepository(report: _sampleReport()),
    );
    await tester.pump();
    await tester.pump();

    expect(find.text('Portfolio Value'), findsOneWidget);
    expect(find.textContaining('95840.22'), findsWidgets);
    expect(find.text('Total Invested'), findsOneWidget);
    expect(find.text('Total Return'), findsOneWidget);

    expect(find.text('HOLDINGS'), findsOneWidget);
    expect(find.text('1 position'), findsOneWidget);
    expect(find.text('AAPL'), findsWidgets);
    expect(find.byKey(const Key('deleteHolding_holding-1')), findsOneWidget);
  });

  testWidgets(
      'analytics unavailable shows a loading note without blocking holdings list',
      (tester) async {
    await _pumpPortfolio(
      tester,
      portfolioRepository: _FakePortfolioRepository(holdings: [_sampleHolding]),
      reportsRepository: _FakeReportsRepository(neverResolve: true),
    );
    await tester.pump();
    await tester.pump();

    expect(find.text('Loading portfolio analytics...'), findsOneWidget);
    // Holdings list still renders even though analytics never resolved.
    expect(find.text('AAPL'), findsWidgets);
    expect(
        find.text('N/A'), findsWidgets); // enrichment columns fall back to N/A
  });

  testWidgets(
      'analytics error shows an explicit message without blocking holdings list',
      (tester) async {
    await _pumpPortfolio(
      tester,
      portfolioRepository: _FakePortfolioRepository(holdings: [_sampleHolding]),
      reportsRepository: _FakeReportsRepository(shouldThrow: true),
    );
    await tester.pump();
    await tester.pump();

    expect(find.textContaining('Analytics unavailable'), findsOneWidget);
    expect(find.text('AAPL'), findsWidgets);
  });

  testWidgets('deleting a holding calls the repository with the correct id',
      (tester) async {
    final repository = _FakePortfolioRepository(holdings: [_sampleHolding]);
    await _pumpPortfolio(
      tester,
      portfolioRepository: repository,
      reportsRepository: _FakeReportsRepository(report: _sampleReport()),
    );
    await tester.pump();
    await tester.pump();

    await tester.tap(find.byKey(const Key('deleteHolding_holding-1')));
    await tester.pump();
    await tester.pump();

    expect(repository.lastDeletedId, 'holding-1');
  });

  testWidgets('Add Holding button opens the add holding dialog',
      (tester) async {
    await _pumpPortfolio(
      tester,
      portfolioRepository: _FakePortfolioRepository(holdings: [_sampleHolding]),
      reportsRepository: _FakeReportsRepository(report: _sampleReport()),
    );
    await tester.pump();
    await tester.pump();

    await tester.tap(find.byKey(const Key('portfolioAddHoldingButton')));
    await tester.pump();

    expect(find.byType(AlertDialog), findsOneWidget);
  });

  group('Portfolio tabs', () {
    testWidgets('all four tabs render, with Holdings selected by default',
        (tester) async {
      await _pumpPortfolio(
        tester,
        portfolioRepository:
            _FakePortfolioRepository(holdings: [_sampleHolding]),
        reportsRepository: _FakeReportsRepository(report: _sampleReport()),
      );
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('portfolioTab_Holdings')), findsOneWidget);
      expect(find.byKey(const Key('portfolioTab_Performance')), findsOneWidget);
      expect(find.byKey(const Key('portfolioTab_Risk')), findsOneWidget);
      expect(find.byKey(const Key('portfolioTab_Benchmark')), findsOneWidget);

      // Holdings tab content visible without any tap.
      expect(find.text('HOLDINGS'), findsOneWidget);
      expect(find.byType(PortfolioHoldingsTable), findsOneWidget);
    });

    testWidgets('switching to Performance tab shows real performance content',
        (tester) async {
      await _pumpPortfolio(
        tester,
        portfolioRepository:
            _FakePortfolioRepository(holdings: [_sampleHolding]),
        reportsRepository: _FakeReportsRepository(report: _sampleReport()),
      );
      await tester.pump();
      await tester.pump();

      await tester.tap(find.byKey(const Key('portfolioTab_Performance')));
      await tester.pump();

      expect(find.text('PERFORMANCE'), findsOneWidget);
      expect(find.textContaining('18.42%'), findsWidgets);
    });

    testWidgets('switching to Risk tab shows real risk metrics',
        (tester) async {
      await _pumpPortfolio(
        tester,
        portfolioRepository:
            _FakePortfolioRepository(holdings: [_sampleHolding]),
        reportsRepository: _FakeReportsRepository(report: _sampleReport()),
      );
      await tester.pump();
      await tester.pump();

      await tester.tap(find.byKey(const Key('portfolioTab_Risk')));
      await tester.pump();

      expect(find.text('RISK METRICS'), findsOneWidget);
      expect(find.text('1.82'), findsWidgets); // Sharpe ratio
    });

    testWidgets(
        'switching to Benchmark tab shows an honest unavailable state, not fabricated data',
        (tester) async {
      await _pumpPortfolio(
        tester,
        portfolioRepository:
            _FakePortfolioRepository(holdings: [_sampleHolding]),
        reportsRepository: _FakeReportsRepository(report: _sampleReport()),
      );
      await tester.pump();
      await tester.pump();

      await tester.tap(find.byKey(const Key('portfolioTab_Benchmark')));
      await tester.pump();

      expect(find.text('BENCHMARK'), findsOneWidget);
      expect(find.text('Benchmark comparison unavailable'), findsOneWidget);
      expect(
        find.text(
          'Historical benchmark data is not currently provided by the '
          'portfolio data source.',
        ),
        findsOneWidget,
      );
      // Never fabricate Alpha/Beta/correlation/monthly bars here.
      expect(find.textContaining('Alpha'), findsNothing);
      expect(find.textContaining('Correlation'), findsNothing);
    });

    testWidgets('Allocation panel remains visible when switching tabs',
        (tester) async {
      await _pumpPortfolio(
        tester,
        portfolioRepository:
            _FakePortfolioRepository(holdings: [_sampleHolding]),
        reportsRepository: _FakeReportsRepository(report: _sampleReport()),
      );
      await tester.pump();
      await tester.pump();

      expect(find.text('ALLOCATION'), findsOneWidget);

      await tester.tap(find.byKey(const Key('portfolioTab_Risk')));
      await tester.pump();

      expect(find.text('ALLOCATION'), findsOneWidget);
    });
  });
}
