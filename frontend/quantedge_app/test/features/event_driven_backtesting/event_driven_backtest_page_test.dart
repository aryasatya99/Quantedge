// Widget tests: EventDrivenBacktestPage (POST /api/v1/backtests)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/event_driven_backtesting/data/event_driven_backtest_repository.dart';
import 'package:quantedge_app/features/event_driven_backtesting/domain/event_driven_backtest_result.dart';
import 'package:quantedge_app/features/event_driven_backtesting/presentation/pages/event_driven_backtest_page.dart';
import 'package:quantedge_app/features/event_driven_backtesting/presentation/providers/event_driven_backtest_provider.dart';

class _FakeEventDrivenBacktestRepository extends EventDrivenBacktestRepository {
  _FakeEventDrivenBacktestRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int callCount = 0;
  String? lastSymbol;
  String? lastStrategy;

  static final _result = BacktestRunResult(
    summary: BacktestSummary(
      initialCapital: 10000,
      finalEquity: 18742,
      totalReturn: 0.8742,
      cagr: 0.1702,
      annualizedVolatility: 0.15,
      sharpeRatio: 1.34,
      sortinoRatio: 1.82,
      calmarRatio: 0.79,
      maxDrawdown: -0.2147,
      maxDrawdownDurationBars: 12,
      totalTrades: 142,
      winningTrades: 81,
      losingTrades: 61,
      winRate: 0.568,
      averageWin: 250.0,
      averageLoss: -120.0,
      profitFactor: 1.73,
      expectancy: 45.5,
      averageHoldingPeriodBars: 8.2,
      benchmarkReturn: null,
      excessReturn: null,
    ),
    equityCurve: [
      BacktestSnapshot(
        timestamp: DateTime(2026, 1, 1),
        totalEquity: 10000,
        drawdown: 0,
        cumulativeReturn: 0,
      ),
      BacktestSnapshot(
        timestamp: DateTime(2026, 1, 2),
        totalEquity: 10500,
        drawdown: 0,
        cumulativeReturn: 0.05,
      ),
    ],
    drawdownCurve: [0.0, -0.02],
    trades: [
      BacktestTrade(
        entryTimestamp: DateTime(2026, 1, 1),
        entryPrice: 100,
        exitTimestamp: DateTime(2026, 1, 5),
        exitPrice: 110,
        quantity: 5,
        netPnl: 50,
        returnPct: 0.1,
        holdingPeriodBars: 4,
      ),
    ],
  );

  @override
  Future<BacktestRunResult> run({
    required String symbol,
    required String timeframe,
    required DateTime startDate,
    required DateTime endDate,
    required double initialCapital,
    required String strategy,
    required Map<String, dynamic> strategyParameters,
    required double commission,
    required double slippage,
    required String positionSizingMethod,
    required double positionSize,
    String? benchmark,
  }) async {
    callCount++;
    lastSymbol = symbol;
    lastStrategy = strategy;
    if (unavailableReason != null) {
      throw BacktestUnavailableException(unavailableReason!);
    }
    return _result;
  }
}

Future<void> _pump(WidgetTester tester, EventDrivenBacktestRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [eventDrivenBacktestRepositoryProvider.overrideWithValue(repository)],
      child: const MaterialApp(home: Scaffold(body: EventDrivenBacktestPage())),
    ),
  );
}

void main() {
  testWidgets('renders configuration form with default values', (tester) async {
    await _pump(tester, _FakeEventDrivenBacktestRepository());

    expect(find.byKey(const Key('backtestSymbolField')), findsOneWidget);
    expect(find.byKey(const Key('backtestTimeframeSelector')), findsOneWidget);
    expect(find.byKey(const Key('backtestStrategySelector')), findsOneWidget);
    expect(find.byKey(const Key('runBacktestButton')), findsOneWidget);
    expect(find.text('BINANCE:BTCUSDT'), findsOneWidget);
  });

  testWidgets('running a backtest calls the repository and renders performance KPIs',
      (tester) async {
    final repository = _FakeEventDrivenBacktestRepository();
    await _pump(tester, repository);

    await tester.tap(find.byKey(const Key('runBacktestButton')));
    await tester.pumpAndSettle();

    expect(repository.callCount, 1);
    expect(repository.lastSymbol, 'BINANCE:BTCUSDT');
    expect(repository.lastStrategy, 'ema_crossover');
    expect(find.text('+87.42%'), findsNothing); // formatted differently, see below
    expect(find.textContaining('87.42%'), findsOneWidget);
    expect(find.textContaining('1.34'), findsWidgets); // Sharpe
    expect(find.text('142'), findsOneWidget); // total trades
  });

  testWidgets('shows a friendly message when the backend reports UNAVAILABLE', (tester) async {
    final repository =
        _FakeEventDrivenBacktestRepository(unavailableReason: 'Only 10 observations available');
    await _pump(tester, repository);

    await tester.tap(find.byKey(const Key('runBacktestButton')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('backtestErrorMessage')), findsOneWidget);
    expect(find.textContaining('Only 10 observations available'), findsOneWidget);
  });

  testWidgets('switching strategy to RSI shows RSI-specific parameter fields', (tester) async {
    await _pump(tester, _FakeEventDrivenBacktestRepository());

    await tester.tap(find.byKey(const Key('backtestStrategySelector')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('RSI Mean Reversion').last);
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('backtestRsiPeriodField')), findsOneWidget);
    expect(find.byKey(const Key('backtestOversoldField')), findsOneWidget);
    expect(find.byKey(const Key('backtestOverboughtField')), findsOneWidget);
    expect(find.byKey(const Key('backtestFastPeriodField')), findsNothing);
  });
}
