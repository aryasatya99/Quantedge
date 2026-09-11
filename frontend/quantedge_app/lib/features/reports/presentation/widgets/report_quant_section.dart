import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../domain/portfolio_report.dart';

/// Beta/Alpha/Sharpe/Fama-French/Kelly SEMUANYA null saat ini karena
/// membutuhkan deret waktu return historis yang tidak disimpan backend
/// (lihat catatan di report_dto.py). Section ini menampilkan status
/// jujur "N/A", bukan angka yang dikarang.
class ReportQuantSection extends StatelessWidget {
  final ReportQuant quant;

  const ReportQuantSection({super.key, required this.quant});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        MetricRow(label: 'Beta', value: quant.beta?.toStringAsFixed(2)),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(label: 'Alpha', value: quant.alpha?.toStringAsFixed(2)),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Sharpe Ratio',
            value: quant.sharpeRatio?.toStringAsFixed(2)),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Kelly Fraction',
            value: quant.kellyFraction?.toStringAsFixed(2)),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
            label: 'Fama-French',
            value: quant.famaFrenchAvailable ? 'Available' : null),
        const SizedBox(height: AppSpacing.sm),
        Text(quant.unavailableNote, style: AppTypography.metricSubLabel),
      ],
    );
  }
}
