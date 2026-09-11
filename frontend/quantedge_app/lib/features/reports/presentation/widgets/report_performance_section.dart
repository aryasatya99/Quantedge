import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../../core/widgets/kpi_grid.dart';
import '../../domain/portfolio_report.dart';

class ReportPerformanceSection extends StatelessWidget {
  final ReportPerformance performance;

  const ReportPerformanceSection({super.key, required this.performance});

  @override
  Widget build(BuildContext context) {
    final color = AppColors.deltaColor(performance.totalReturnPercent);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        KpiGrid(
          maxColumns: 2,
          cards: [
            KpiCard(
              label: 'Total Return',
              value: '${performance.totalReturnPercent.toStringAsFixed(2)}%',
              accentColor: color,
            ),
            KpiCard(
              label: 'Cumulative Return',
              value:
                  '${performance.cumulativeReturnPercent.toStringAsFixed(2)}%',
              accentColor: color,
            ),
          ],
        ),
        if (!performance.periodReturnAvailable) ...[
          const SizedBox(height: AppSpacing.md),
          Text(performance.note, style: AppTypography.metricSubLabel),
        ],
      ],
    );
  }
}
