import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../risk_analytics/domain/stress_test_result.dart';
import '../../domain/portfolio_report.dart';

class ReportRiskSection extends StatelessWidget {
  final ReportRisk risk;

  const ReportRiskSection({super.key, required this.risk});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        MetricRow(
          label: 'Volatility',
          value: risk.volatility?.toStringAsFixed(2),
          subLabel: risk.volatility == null ? risk.unavailableNote : null,
        ),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
          label: 'Sharpe Ratio',
          value: risk.sharpeRatio?.toStringAsFixed(2),
          subLabel: risk.sharpeRatio == null ? risk.unavailableNote : null,
        ),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
          label: 'VaR (95%)',
          value: risk.valueAtRisk95?.toStringAsFixed(2),
          subLabel: risk.valueAtRisk95 == null ? risk.unavailableNote : null,
          valueColor: AppColors.negative,
        ),
        const SizedBox(height: AppSpacing.lg),
        const Text('STRESS TEST SCENARIOS', style: AppTypography.sectionLabel),
        const SizedBox(height: AppSpacing.md),
        if (risk.stressTests.isEmpty)
          const Text('No stress test scenarios available.',
              style: AppTypography.metricSubLabel)
        else
          Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (var i = 0; i < risk.stressTests.length; i++) ...[
                if (i > 0) const Divider(color: AppColors.border, height: 24),
                _StressTestRow(scenario: risk.stressTests[i]),
              ],
            ],
          ),
      ],
    );
  }
}

class _StressTestRow extends StatelessWidget {
  final StressTestResult scenario;

  const _StressTestRow({required this.scenario});

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(scenario.scenario,
                  style: AppTypography.metricValue.copyWith(fontSize: 13)),
              const SizedBox(height: 2),
              Text(
                '${scenario.priceShockPercent.toStringAsFixed(1)}% shock → '
                '\$${scenario.portfolioValueAfter.toStringAsFixed(2)}',
                style: AppTypography.metricSubLabel,
              ),
            ],
          ),
        ),
        Text(
          '-\$${scenario.absoluteLoss.toStringAsFixed(2)}',
          style: const TextStyle(
            color: AppColors.negative,
            fontWeight: FontWeight.w700,
            fontFamily: 'monospace',
            fontSize: 13,
          ),
        ),
      ],
    );
  }
}
