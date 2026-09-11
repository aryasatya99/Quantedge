// Widget tests: FactorRegressionTab (POST /portfolio-theory/factor-model)

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/portfolio_theory/data/portfolio_theory_repository.dart';
import 'package:quantedge_app/features/portfolio_theory/domain/factor_regression_result.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/providers/portfolio_theory_provider.dart';
import 'package:quantedge_app/features/portfolio_theory/presentation/widgets/factor_regression_tab.dart';

class _FakeRepository extends PortfolioTheoryRepository {
  _FakeRepository() : super(Dio());

  @override
  Future<FactorRegressionResult> analyzeFactorModel({
    required List<double> assetReturns,
    required Map<String, List<double>> factorReturns,
  }) async {
    return const FactorRegressionResult(
      alpha: 0.0002,
      factorLoadings: {'market': 1.1, 'smb': 0.3, 'hml': -0.2},
      residuals: [0.001, -0.002],
      predictedReturns: [0.01, 0.02],
      rSquared: 0.72,
      adjustedRSquared: 0.70,
    );
  }
}

void main() {
  testWidgets(
      'FactorRegressionTab renders alpha, R-squared and factor loadings',
      (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          portfolioTheoryRepositoryProvider.overrideWithValue(_FakeRepository())
        ],
        child: const MaterialApp(home: Scaffold(body: FactorRegressionTab())),
      ),
    );

    await tester.tap(find.byKey(const Key('factorRegressionRunButton')));
    await tester.pump();
    await tester.pump();

    expect(find.byKey(const Key('factorRegressionResult')), findsOneWidget);
    expect(find.textContaining('0.7200'), findsOneWidget);
    expect(find.text('market'), findsOneWidget);
    expect(find.text('smb'), findsOneWidget);
    expect(find.text('hml'), findsOneWidget);
  });
}
