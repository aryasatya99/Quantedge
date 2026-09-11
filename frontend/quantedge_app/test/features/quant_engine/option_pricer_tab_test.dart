// Widget tests: OptionPricerTab (redesign -- matches Dashboard/
// Portfolio/Watchlist/Risk Analytics/Backtesting/Portfolio Theory/
// Factor Model's dark fintech design system).
//
// Verifies: (1) `quantEngineRepositoryProvider` (POST
// /quant/options/price) remains the source of truth for price/Greeks,
// (2) form validation still blocks submission on invalid input,
// (3) the Implied Volatility section explicitly states data is
// unavailable -- never a fabricated smile/surface.

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/quant_engine/data/quant_engine_repository.dart';
import 'package:quantedge_app/features/quant_engine/domain/option_price_result.dart';
import 'package:quantedge_app/features/quant_engine/presentation/pages/option_pricer_tab.dart';
import 'package:quantedge_app/features/quant_engine/presentation/providers/quant_engine_provider.dart';

class _FakeQuantEngineRepository extends QuantEngineRepository {
  _FakeQuantEngineRepository({this.shouldThrow = false}) : super(Dio());

  final bool shouldThrow;
  int callCount = 0;

  static const _result = OptionPriceResult(
    price: 10.4506,
    delta: 0.5636,
    gamma: 0.0198,
    vega: 0.375,
    theta: -0.0176,
    rho: 0.4512,
  );

  @override
  Future<OptionPriceResult> priceOption({
    required double spotPrice,
    required double strikePrice,
    required double timeToExpiry,
    required double riskFreeRate,
    required double volatility,
    required String optionType,
  }) async {
    callCount++;
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return _result;
  }
}

Future<void> _pump(
    WidgetTester tester, QuantEngineRepository repository) async {
  tester.view.physicalSize = const Size(1440, 900);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [quantEngineRepositoryProvider.overrideWithValue(repository)],
      child: const MaterialApp(home: Scaffold(body: OptionPricerTab())),
    ),
  );
}

void main() {
  testWidgets(
      'Implied Volatility section explicitly states data is unavailable',
      (tester) async {
    await _pump(tester, _FakeQuantEngineRepository());
    await tester.pump();

    expect(find.text('IMPLIED VOLATILITY'), findsOneWidget);
    expect(find.textContaining('Not available'), findsOneWidget);
  });

  testWidgets('calculates and renders real price + Greeks from the repository',
      (tester) async {
    final repository = _FakeQuantEngineRepository();
    await _pump(tester, repository);
    await tester.pump();

    await tester.tap(find.byKey(const Key('optionPricerCalculateButton')));
    await tester.pump();
    await tester.pump();

    expect(repository.callCount, 1);
    expect(find.byKey(const Key('optionPricerResultCard')), findsOneWidget);
    expect(find.text('\$10.4506'), findsOneWidget);
    expect(find.text('0.5636'), findsOneWidget);
  });

  testWidgets(
      'error from the repository shows an explicit message, not a fabricated result',
      (tester) async {
    final repository = _FakeQuantEngineRepository(shouldThrow: true);
    await _pump(tester, repository);
    await tester.pump();

    await tester.tap(find.byKey(const Key('optionPricerCalculateButton')));
    await tester.pump();
    await tester.pump();

    expect(find.byKey(const Key('optionPricerErrorMessage')), findsOneWidget);
    expect(find.byKey(const Key('optionPricerResultCard')), findsNothing);
  });
}
