import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../reports/domain/portfolio_report.dart';

/// Portfolio performance summary (cumulative return + period note) --
/// from `ReportPerformance`/`ReportPeriod` (GET /reports/portfolio,
/// the same provider Dashboard/Reports already use).
class PortfolioPerformanceCard extends StatelessWidget {
  final ReportPeriod period;
  final ReportPerformance performance;

  const PortfolioPerformanceCard(
      {super.key, required this.period, required this.performance});

  @override
  Widget build(BuildContext context) {
    final color = AppColors.deltaColor(performance.cumulativeReturnPercent);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(period.label, style: AppTypography.cardLabel),
        const SizedBox(height: AppSpacing.sm),
        Text(
          '${performance.cumulativeReturnPercent >= 0 ? '+' : ''}'
          '${performance.cumulativeReturnPercent.toStringAsFixed(2)}%',
          style: AppTypography.kpiValue.copyWith(color: color, fontSize: 32),
        ),
        const SizedBox(height: AppSpacing.xs),
        const Text('Cumulative return', style: AppTypography.metricSubLabel),
        if (!performance.periodReturnAvailable) ...[
          const SizedBox(height: AppSpacing.md),
          Text(performance.note, style: AppTypography.metricSubLabel),
        ],
      ],
    );
  }
}
