import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../reports/domain/portfolio_report.dart';

/// "Risk Overview" card -- HANYA field yang benar-benar ada di
/// `ReportRisk`/`ReportQuant` (GET /reports/portfolio). Sortino Ratio
/// di referensi visual TIDAK ditampilkan sebagai angka riil karena
/// backend TIDAK menghitung Sortino untuk portfolio riil (hanya untuk
/// hasil backtest/strategi) -- field ini ditampilkan N/A eksplisit.
class DashboardRiskOverviewCard extends StatelessWidget {
  final ReportRisk risk;
  final ReportQuant quant;

  const DashboardRiskOverviewCard(
      {super.key, required this.risk, required this.quant});

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(color: AppColors.border),
        borderRadius: BorderRadius.circular(10),
      ),
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('RISK OVERVIEW', style: AppTypography.sectionLabel),
          const SizedBox(height: AppSpacing.sm),
          MetricRow(
            label: 'Value at Risk (95%)',
            value: risk.valueAtRisk95 != null
                ? '-\$${risk.valueAtRisk95!.abs().toStringAsFixed(2)}'
                : null,
            subLabel: '1-day VaR',
            valueColor: AppColors.negative,
          ),
          const Divider(color: AppColors.border, height: AppSpacing.lg),
          MetricRow(
            label: 'Volatility (Ann.)',
            value: risk.volatility != null
                ? '${(risk.volatility! * 100).toStringAsFixed(1)}%'
                : null,
            subLabel: 'Annualized',
            valueColor: AppColors.warning,
          ),
          const Divider(color: AppColors.border, height: AppSpacing.lg),
          MetricRow(
            label: 'Alpha',
            value: quant.alpha != null
                ? '${quant.alpha! >= 0 ? '+' : ''}${(quant.alpha! * 100).toStringAsFixed(2)}%'
                : null,
            subLabel: quant.alpha == null
                ? quant.unavailableNote
                : 'Excess return vs benchmark',
            valueColor: quant.alpha != null
                ? AppColors.deltaColor(quant.alpha!)
                : AppColors.textMuted,
          ),
          const Divider(color: AppColors.border, height: AppSpacing.lg),
          MetricRow(
            label: 'Sortino Ratio',
            value: null,
            subLabel:
                'Not tracked for live portfolios yet (only available for backtest results)',
          ),
        ],
      ),
    );
  }
}
