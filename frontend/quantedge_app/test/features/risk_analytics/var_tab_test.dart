// Widget tests: VarTab (POST /risk/var, POST /risk/var/historical)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/risk_analytics/data/risk_analytics_repository.dart';
import 'package:quantedge_app/features/risk_analytics/domain/var_result.dart';
import 'package:quantedge_app/features/risk_analytics/presentation/providers/risk_analytics_provider.dart';
import 'package:quantedge_app/features/risk_analytics/presentation/widgets/var_tab.dart';

class _FakeRiskAnalyticsRepository extends RiskAnalyticsRepository {
  _FakeRiskAnalyticsRepository({this.unavailableReason}) : super(Dio());

  final String? unavailableReason;
  int demoCallCount = 0;
  int historicalCallCount = 0;
  String? lastHistoricalSymbol;

  static const _result = VarResult(
    historicalVar: 0.02,
    parametricVar: 0.019,
    conditionalVar: 0.03,
  );

  @override
  Future<VarResult> calculateVar({
    required List<double> returns,
    double confidenceLevel = 0.95,
  }) async {
    demoCallCount++;
    return _result;
  }

  @override
  Future<VarResult> calculateVarFromHistoricalData({
    required String symbol,
    required DateTime startDate,
    required DateTime endDate,
    double confidenceLevel = 0.95,
  }) async {
    historicalCallCount++;
    lastHistoricalSymbol = symbol;
    if (unavailableReason != null) {
      throw RiskDataUnavailableException(unavailableReason!);
    }
    return _result;
  }
}

Future<void> _pump(
    WidgetTester tester, RiskAnalyticsRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        riskAnalyticsRepositoryProvider.overrideWithValue(repository)
      ],
      child: const MaterialApp(home: Scaffold(body: VarTab())),
    ),
  );
}

void main() {
  group('VarTab', () {
    testWidgets('defaults to demo mode and calculates from manual returns',
        (tester) async {
      final repository = _FakeRiskAnalyticsRepository();
      await _pump(tester, repository);

      await tester.tap(find.byKey(const Key('varCalculateButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.demoCallCount, 1);
      expect(repository.historicalCallCount, 0);
      expect(find.byKey(const Key('varResultCard')), findsOneWidget);
    });

    testWidgets(
        'real mode reveals selector and calculates from historical data',
        (tester) async {
      final repository = _FakeRiskAnalyticsRepository();
      await _pump(tester, repository);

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

      await tester.ensureVisible(find.byKey(const Key('varCalculateButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('varCalculateButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.historicalCallCount, 1);
      expect(repository.lastHistoricalSymbol, 'MSFT');
      expect(repository.demoCallCount, 0);
      expect(find.byKey(const Key('varResultCard')), findsOneWidget);
    });

    testWidgets(
        'real mode shows backend unavailable reason, not a fabricated result',
        (tester) async {
      final repository = _FakeRiskAnalyticsRepository(
        unavailableReason:
            'Only 1 historical observation(s) available for MSFT.',
      );
      await _pump(tester, repository);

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

      await tester.ensureVisible(find.byKey(const Key('varCalculateButton')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('varCalculateButton')));
      await tester.pump();
      await tester.pump();

      expect(find.byKey(const Key('varErrorMessage')), findsOneWidget);
      expect(
        find.textContaining(
            'Only 1 historical observation(s) available for MSFT.'),
        findsOneWidget,
      );
      expect(find.byKey(const Key('varResultCard')), findsNothing);
    });
  });
}
