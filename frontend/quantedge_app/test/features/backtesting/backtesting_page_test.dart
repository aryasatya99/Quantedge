// Widget tests: BacktestingPage
//
// Memverifikasi Demo/Real toggle, HistoricalDataSelector, dan error
// handling untuk mode Real -- menggunakan fake repository (tanpa
// jaringan sungguhan).

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/core/models/trade.dart';
import 'package:quantedge_app/features/backtesting/data/backtesting_repository.dart';
import 'package:quantedge_app/features/backtesting/domain/backtest_result.dart';
import 'package:quantedge_app/features/backtesting/presentation/pages/backtesting_page.dart';
import 'package:quantedge_app/features/backtesting/presentation/providers/backtesting_provider.dart';

class _FakeBacktestingRepository extends BacktestingRepository {
  _FakeBacktestingRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  String? lastHistoricalSymbol;

  static const _result = BacktestResult(
    totalReturn: 0.1,
    annualizedReturn: 0.12,
    annualizedVolatility: 0.18,
    sharpeRatio: 0.6,
    sortinoRatio: 0.7,
    calmarRatio: 1.5,
    maxDrawdown: 0.07,
    numTrades: 5,
    winRate: 0.5,
    equityCurve: [10000, 10100, 11000],
  );

  double? lastTransactionCostPct;
  double? lastSlippagePct;
  double? lastSpreadCostPct;
  double? lastFixedFee;

  @override
  Future<BacktestResult> runBacktest({
    required List<double> prices,
    required int shortWindow,
    required int longWindow,
    required double initialCapital,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    double spreadCostPct = 0.0,
    double fixedFee = 0.0,
  }) async {
    demoCallCount++;
    lastTransactionCostPct = transactionCostPct;
    lastSlippagePct = slippagePct;
    lastSpreadCostPct = spreadCostPct;
    lastFixedFee = fixedFee;
    return _result;
  }

  @override
  Future<BacktestResult> runBacktestFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    required int shortWindow,
    required int longWindow,
    required double initialCapital,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    double spreadCostPct = 0.0,
    double fixedFee = 0.0,
    bool includeTrades = false,
  }) async {
    historicalCallCount++;
    lastHistoricalSymbol = symbol;
    lastTransactionCostPct = transactionCostPct;
    lastSlippagePct = slippagePct;
    lastSpreadCostPct = spreadCostPct;
    lastFixedFee = fixedFee;
    if (unavailableReason != null) {
      throw BacktestDataUnavailableException(unavailableReason!);
    }
    return _result;
  }
}

Future<void> _pumpPage(
    WidgetTester tester, BacktestingRepository repository) async {
  // Wide viewport: the redesigned page uses a responsive two-column
  // (config | results) layout above 900px, and several fields would
  // otherwise be scrolled out of reach on the default 800x600 test
  // surface.
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [backtestingRepositoryProvider.overrideWithValue(repository)],
      // BacktestingPage no longer renders its own Scaffold/AppBar (redesign
      // -- AppShell's topbar already shows the page title, same as
      // Dashboard/Portfolio/Watchlist), so the test provides one directly.
      child: const MaterialApp(home: Scaffold(body: BacktestingPage())),
    ),
  );
}

void main() {
  group('BacktestingPage', () {
    testWidgets('defaults to demo mode and runs synthetic backtest',
        (tester) async {
      final repository = _FakeBacktestingRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.tap(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.demoCallCount, 1);
      expect(repository.historicalCallCount, 0);
      expect(find.byKey(const Key('backtestResultColumn')), findsOneWidget);
      expect(find.text('Sortino Ratio'), findsOneWidget);
      expect(find.text('Calmar Ratio'), findsOneWidget);
      expect(find.textContaining('0.700'), findsOneWidget); // sortinoRatio
      expect(find.textContaining('1.500'), findsOneWidget); // calmarRatio
    });

    testWidgets(
        'real mode reveals HistoricalDataSelector and runs historical backtest',
        (tester) async {
      final repository = _FakeBacktestingRepository();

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

      await tester.ensureVisible(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastHistoricalSymbol, 'MSFT');
      expect(repository.demoCallCount, 0);
      expect(find.byKey(const Key('backtestResultColumn')), findsOneWidget);
    });

    testWidgets(
        'real mode without symbol/dates shows validation snackbar, no call',
        (tester) async {
      final repository = _FakeBacktestingRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.tap(find.text('Real (historical)'));
      await tester.pump();

      await tester.enterText(
          find.byKey(const Key('historicalDataSelectorSymbolField')), '');
      await tester.ensureVisible(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('backtestRunButton')));
      await tester.pump();

      expect(find.byType(SnackBar), findsOneWidget);
      expect(repository.historicalCallCount, 0);
    });

    testWidgets(
        'real mode shows backend unavailable reason, not a fabricated result',
        (tester) async {
      final repository = _FakeBacktestingRepository(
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

      await tester.ensureVisible(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('backtestErrorMessage')), findsOneWidget);
      expect(
        find.textContaining(
            'Only 10 historical observation(s) available for MSFT.'),
        findsOneWidget,
      );
      expect(find.byKey(const Key('backtestResultColumn')), findsNothing);
    });

    testWidgets('transaction costs disabled by default, sends zero costs',
        (tester) async {
      final repository = _FakeBacktestingRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      expect(find.byKey(const Key('commissionField')), findsNothing);
      await tester.tap(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.lastTransactionCostPct, 0.0);
      expect(repository.lastSlippagePct, 0.0);
      expect(repository.lastSpreadCostPct, 0.0);
      expect(repository.lastFixedFee, 0.0);
    });

    testWidgets(
        'enabling transaction costs reveals fields and sends entered values',
        (tester) async {
      final repository = _FakeBacktestingRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.tap(find.byKey(const Key('transactionCostsToggle')));
      await tester.pump();

      expect(find.byKey(const Key('commissionField')), findsOneWidget);
      expect(find.byKey(const Key('slippageField')), findsOneWidget);
      expect(find.byKey(const Key('spreadField')), findsOneWidget);
      expect(find.byKey(const Key('fixedFeeField')), findsOneWidget);

      await tester.enterText(find.byKey(const Key('commissionField')), '0.001');
      await tester.enterText(find.byKey(const Key('slippageField')), '0.002');
      await tester.enterText(find.byKey(const Key('spreadField')), '0.003');
      await tester.enterText(find.byKey(const Key('fixedFeeField')), '5');

      await tester.ensureVisible(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.lastTransactionCostPct, 0.001);
      expect(repository.lastSlippagePct, 0.002);
      expect(repository.lastSpreadCostPct, 0.003);
      expect(repository.lastFixedFee, 5.0);
    });

    testWidgets(
        'demo mode shows trade log unavailable note (no includeTrades support)',
        (tester) async {
      final repository = _FakeBacktestingRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.tap(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.pump();

      await tester.tap(find.text('Trade Log'));
      await tester.pumpAndSettle();

      expect(find.text('TRADE LOG'), findsOneWidget);
      expect(find.textContaining('only available in Real (historical) mode'),
          findsOneWidget);
    });

    testWidgets(
        'real mode requests includeTrades and renders the real trade log',
        (tester) async {
      final repository = _FakeHistoricalTradesRepository();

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

      await tester.ensureVisible(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('backtestRunButton')));
      await tester.pump();
      await tester.pump();

      await tester.tap(find.text('Trade Log'));
      await tester.pumpAndSettle();

      expect(repository.lastIncludeTrades, true);
      expect(find.text('Long'), findsOneWidget);
      expect(find.textContaining('+3.50%'), findsOneWidget);
    });
  });
}

class _FakeHistoricalTradesRepository extends BacktestingRepository {
  _FakeHistoricalTradesRepository() : super(Dio());

  bool? lastIncludeTrades;

  static const _resultWithTrades = BacktestResult(
    totalReturn: 0.1,
    annualizedReturn: 0.12,
    annualizedVolatility: 0.18,
    sharpeRatio: 0.6,
    sortinoRatio: 0.7,
    calmarRatio: 1.5,
    maxDrawdown: 0.07,
    numTrades: 1,
    winRate: 1.0,
    equityCurve: [10000, 10350],
    trades: [
      Trade(
        entryIndex: 0,
        exitIndex: 10,
        direction: 'Long',
        returnPct: 0.035,
        holdingPeriods: 10,
        isOpenAtEnd: false,
        entryDate: '2024-01-15',
        exitDate: '2024-01-25',
      ),
    ],
  );

  @override
  Future<BacktestResult> runBacktestFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    required int shortWindow,
    required int longWindow,
    required double initialCapital,
    double transactionCostPct = 0.0,
    double slippagePct = 0.0,
    double spreadCostPct = 0.0,
    double fixedFee = 0.0,
    bool includeTrades = false,
  }) async {
    lastIncludeTrades = includeTrades;
    return _resultWithTrades;
  }
}
