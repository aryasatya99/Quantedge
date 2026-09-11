import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../domain/factor_regression_result.dart';
import '../providers/portfolio_theory_provider.dart';

/// POST /portfolio-theory/factor-model -- Generic Multi-Factor Model
/// (R = alpha + F*beta + epsilon) via OLS. `factor_returns` bebas
/// ditentukan caller (bukan whitelist Fama-French). BEDA dari fitur
/// klasifikasi 'factor_model' lainnya di aplikasi ini -- lihat backend
/// FactorRegressionService untuk penjelasan.
class FactorRegressionTab extends ConsumerStatefulWidget {
  const FactorRegressionTab({super.key});

  @override
  ConsumerState<FactorRegressionTab> createState() =>
      _FactorRegressionTabState();
}

class _FactorRegressionTabState extends ConsumerState<FactorRegressionTab> {
  bool _isLoading = false;
  FactorRegressionResult? _result;
  String? _error;

  Future<void> _run() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final repository = ref.read(portfolioTheoryRepositoryProvider);
      final data = repository.generateSyntheticMarketData();

      final result = await repository.analyzeFactorModel(
        assetReturns: data['assetB'] as List<double>,
        factorReturns: {
          'market': data['market'] as List<double>,
          'smb': data['smb'] as List<double>,
          'hml': data['hml'] as List<double>,
        },
      );
      setState(() => _result = result);
    } catch (e) {
      setState(() => _error = 'Gagal menjalankan factor regression: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 700),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                'Regresi multi-faktor generik (OLS) dengan faktor bebas ditentukan -- '
                'demo ini memakai market/SMB/HML sebagai contoh. Demo memakai data '
                'sintetis, BUKAN data pasar riil.',
                style: AppTypography.metricSubLabel,
              ),
              const SizedBox(height: 20),
              FilledButton(
                key: const Key('factorRegressionRunButton'),
                onPressed: _isLoading ? null : _run,
                child: _isLoading
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Run Factor Regression'),
              ),
              const SizedBox(height: 20),
              if (_error != null)
                Text(
                  _error!,
                  key: const Key('factorRegressionError'),
                  style: const TextStyle(color: AppColors.negative),
                ),
              if (_result != null) _buildResult(context, _result!),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildResult(BuildContext context, FactorRegressionResult result) {
    return Column(
      key: const Key('factorRegressionResult'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionCard(
          title: 'REGRESSION RESULT',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              MetricRow(label: 'Alpha', value: result.alpha.toStringAsFixed(6)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(label: 'R²', value: result.rSquared.toStringAsFixed(4)),
              const Divider(color: AppColors.border, height: 24),
              MetricRow(
                  label: 'Adjusted R²',
                  value: result.adjustedRSquared.toStringAsFixed(4)),
            ],
          ),
        ),
        const SizedBox(height: 16),
        SectionCard(
          title: 'FACTOR LOADINGS',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              for (var i = 0; i < result.factorLoadings.length; i++) ...[
                if (i > 0) const Divider(color: AppColors.border, height: 24),
                MetricRow(
                  label: result.factorLoadings.keys.elementAt(i),
                  value: result.factorLoadings.values
                      .elementAt(i)
                      .toStringAsFixed(4),
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }
}
