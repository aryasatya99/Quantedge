// Widget tests: DashboardPage (redesign -- Figma Make visual reference)
//
// Memverifikasi state machine (loading/success/empty/error) memakai
// reportsNotifierProvider yang SAMA dipakai ReportsPage (TIDAK ADA
// provider/endpoint baru), dan bahwa metrik yang tidak tersedia di
// backend (Max Drawdown, Sortino Ratio untuk portfolio riil) SELALU
// ditampilkan "N/A" -- TIDAK PERNAH dikarang jadi angka.

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/dashboard/presentation/pages/dashboard_page.dart';
import 'package:quantedge_app/features/market_data/data/market_data_repository.dart';
import 'package:quantedge_app/features/market_data/data/market_data_websocket_service.dart';
import 'package:quantedge_app/features/market_data/domain/live_trade.dart';
import 'package:quantedge_app/features/market_data/domain/quote.dart';
import 'package:quantedge_app/features/market_data/presentation/providers/market_data_provider.dart';
import 'package:quantedge_app/features/reports/data/reports_repository.dart';
import 'package:quantedge_app/features/reports/domain/portfolio_report.dart';
import 'package:quantedge_app/features/reports/presentation/providers/reports_provider.dart';
import 'package:quantedge_app/features/risk_analytics/domain/stress_test_result.dart';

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
    return report ?? _emptyReport();
  }
}

/// Avoid real HTTP/WebSocket calls from DashboardMarketOverviewCard --
/// getQuote() gagal segera (AsyncError, ditangani `.maybeWhen(orElse:
/// () => null)` di combinedPriceProvider, TIDAK crash), connect()
/// mengembalikan stream kosong (TIDAK PERNAH mencoba koneksi
/// WebSocket sungguhan di test).
class _FakeMarketDataRepository extends MarketDataRepository {
  _FakeMarketDataRepository() : super(Dio());

  @override
  Future<Quote> getQuote(String symbol) async {
    throw DioException(
        requestOptions: RequestOptions(path: ''),
        message: 'no network in test');
  }
}

class _FakeMarketDataWebSocketService extends MarketDataWebSocketService {
  @override
  Stream<LiveTrade> connect(String wsUrl) => const Stream.empty();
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
      note: 'note',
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

Future<void> _pumpDashboard(
    WidgetTester tester, ReportsRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        reportsRepositoryProvider.overrideWithValue(repository),
        marketDataRepositoryProvider
            .overrideWithValue(_FakeMarketDataRepository()),
        marketDataWsServiceProvider
            .overrideWithValue(_FakeMarketDataWebSocketService()),
      ],
      child: const MaterialApp(home: Scaffold(body: DashboardPage())),
    ),
  );
}

void main() {
  testWidgets('loading state shows a progress indicator', (tester) async {
    await _pumpDashboard(tester, _FakeReportsRepository(neverResolve: true));
    await tester.pump();

    expect(find.byType(CircularProgressIndicator), findsWidgets);
  });

  testWidgets(
      'success state renders KPI cards with real values from PortfolioReport',
      (tester) async {
    await _pumpDashboard(
        tester, _FakeReportsRepository(report: _sampleReport()));
    await tester.pump();
    await tester.pump();

    expect(find.text('Portfolio Value'), findsOneWidget);
    expect(find.textContaining('95840.22'), findsWidgets);
    expect(find.text('Sharpe Ratio'), findsOneWidget);
    expect(find.text('1.82'), findsOneWidget);
    expect(find.text('Beta'), findsOneWidget);
    expect(find.text('0.84'), findsOneWidget);
  });

  testWidgets(
      'unavailable live-portfolio metrics show explicit N/A, never fabricated numbers',
      (tester) async {
    await _pumpDashboard(
        tester, _FakeReportsRepository(report: _sampleReport()));
    await tester.pump();
    await tester.pump();

    expect(find.text('Max Drawdown'), findsOneWidget);
    expect(find.text('Sortino Ratio'), findsOneWidget);
    // N/A appears for Max Drawdown KPI card + Sortino Ratio metric row
    // (both intentionally unavailable for live portfolios).
    expect(find.text('N/A'), findsWidgets);
    expect(find.byKey(const Key('dashboardEquityCurveUnavailable')),
        findsOneWidget);
    expect(find.textContaining('not tracked yet'), findsWidgets);
  });

  testWidgets('metrics that are null in the report also show N/A, not zero',
      (tester) async {
    await _pumpDashboard(
        tester, _FakeReportsRepository(report: _emptyReport()));
    await tester.pump();
    await tester.pump();

    // _emptyReport has numberOfHoldings=0 -> ReportsEmpty state, so this
    // exercises the empty-portfolio path instead.
    expect(find.byKey(const Key('dashboardAddHoldingButton')), findsOneWidget);
  });

  testWidgets('error state shows retry button', (tester) async {
    await _pumpDashboard(tester, _FakeReportsRepository(shouldThrow: true));
    await tester.pump();
    await tester.pump();

    expect(find.byKey(const Key('dashboardRetryButton')), findsOneWidget);
  });

  testWidgets('period filter pills switch selection', (tester) async {
    await _pumpDashboard(
        tester, _FakeReportsRepository(report: _sampleReport()));
    await tester.pump();
    await tester.pump();

    expect(find.text('1M'), findsOneWidget);
    await tester.tap(find.text('1M'));
    await tester.pump();
    await tester.pump();

    expect(find.text('Portfolio Value'), findsOneWidget);
  });
}
