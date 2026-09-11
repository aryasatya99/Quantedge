// Widget tests: FactorModelPage
//
// Memverifikasi state machine (initial/loading/success/empty/error),
// rendering factor cards (available & unavailable), dan refresh --
// menggunakan fake repository (tanpa jaringan sungguhan).

import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/factor_model/data/factor_model_repository.dart';
import 'package:quantedge_app/features/factor_model/domain/factor_model.dart';
import 'package:quantedge_app/features/factor_model/presentation/pages/factor_model_page.dart';
import 'package:quantedge_app/features/factor_model/presentation/providers/factor_model_provider.dart';

class _FakeFactorModelRepository extends FactorModelRepository {
  _FakeFactorModelRepository({
    this.result,
    this.shouldThrow = false,
    this.neverResolve = false,
  }) : super(Dio());

  final FactorModelResult? result;
  final bool shouldThrow;
  final bool neverResolve;

  int callCount = 0;

  @override
  Future<FactorModelResult> analyzeFactorModel({
    List<String>? factorIds,
    List<double>? assetReturns,
    Map<String, List<double>>? factorReturns,
  }) async {
    callCount++;
    if (neverResolve) {
      return Completer<FactorModelResult>().future;
    }
    if (shouldThrow) {
      throw DioException(
          requestOptions: RequestOptions(path: ''), message: 'network error');
    }
    return result ?? _defaultResult();
  }
}

FactorModelResult _defaultResult() {
  return const FactorModelResult(
    portfolioValue: 1500.0,
    factors: [
      FactorExposure(
        factorId: 'MARKET',
        name: 'Market',
        status: FactorStatus.available,
        exposure: 1.12,
        contribution: 0.034,
        reason: null,
      ),
      FactorExposure(
        factorId: 'MOMENTUM',
        name: 'Momentum',
        status: FactorStatus.unavailable,
        exposure: null,
        contribution: null,
        reason: 'Required historical price series is not available',
      ),
    ],
    totalFactorContribution: 0.034,
    explanation: 'Factor exposure dihitung sebagai beta.',
    generatedAt: '2026-08-11T00:00:00Z',
  );
}

Future<void> _pumpPage(
    WidgetTester tester, FactorModelRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [factorModelRepositoryProvider.overrideWithValue(repository)],
      // FactorModelPage no longer renders its own Scaffold/AppBar (redesign
      // -- AppShell's topbar already shows the page title, same as
      // Dashboard/Portfolio/Watchlist/Backtesting), so the test provides one.
      child: const MaterialApp(home: Scaffold(body: FactorModelPage())),
    ),
  );
}

void main() {
  group('FactorModelPage', () {
    testWidgets('loading state shows a progress indicator', (tester) async {
      final repository = _FakeFactorModelRepository(neverResolve: true);

      await _pumpPage(tester, repository);
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsOneWidget);
    });

    testWidgets('successful state renders portfolio value and factor cards',
        (tester) async {
      final repository = _FakeFactorModelRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('\$1500.00'), findsOneWidget);
      expect(find.text('Market'), findsOneWidget);
      expect(find.text('Momentum'), findsOneWidget);
    });

    testWidgets('available factor shows exposure and contribution values',
        (tester) async {
      final repository = _FakeFactorModelRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.textContaining('Exposure: 1.120'), findsOneWidget);
      expect(find.text('Contribution: 0.0340'), findsOneWidget);
      expect(find.text('AVAILABLE'), findsOneWidget);
    });

    testWidgets('unavailable factor shows reason instead of fabricated numbers',
        (tester) async {
      final repository = _FakeFactorModelRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('UNAVAILABLE'), findsOneWidget);
      expect(
        find.textContaining(
            'Required historical price series is not available'),
        findsOneWidget,
      );
    });

    testWidgets('empty state shows empty message, not an error',
        (tester) async {
      final repository = _FakeFactorModelRepository(
        result: const FactorModelResult(
          portfolioValue: 0,
          factors: [],
          totalFactorContribution: 0,
          explanation: '',
          generatedAt: '2026-08-11T00:00:00Z',
        ),
      );

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('No factor data available.'), findsOneWidget);
      expect(find.text('Unable to load factor model.'), findsNothing);
    });

    testWidgets('error state shows retry button and retry re-fetches',
        (tester) async {
      final repository = _FakeFactorModelRepository(shouldThrow: true);

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      expect(find.text('Unable to load factor model.'), findsOneWidget);
      expect(find.widgetWithText(FilledButton, 'Retry'), findsOneWidget);

      final callCountBeforeRetry = repository.callCount;
      await tester.tap(find.widgetWithText(FilledButton, 'Retry'));
      await tester.pump();
      await tester.pump();

      expect(repository.callCount, callCountBeforeRetry + 1);
    });

    testWidgets('refresh button re-fetches the analysis', (tester) async {
      final repository = _FakeFactorModelRepository();

      await _pumpPage(tester, repository);
      await tester.pump();
      await tester.pump();

      final callCountBefore = repository.callCount;
      await tester.tap(find.byKey(const Key('factorModelRefreshButton')));
      await tester.pump();
      await tester.pump();

      expect(repository.callCount, callCountBefore + 1);
    });
  });
}
