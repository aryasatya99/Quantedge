import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../../core/widgets/kpi_grid.dart';
import '../../domain/portfolio_report.dart';

class ReportSummaryCard extends StatelessWidget {
  final ReportSummary summary;

  const ReportSummaryCard({super.key, required this.summary});

  String _formatCurrency(double value) {
    final sign = value < 0 ? '-' : '';
    return '$sign\$${value.abs().toStringAsFixed(2)}';
  }

  @override
  Widget build(BuildContext context) {
    final pnlColor = AppColors.deltaColor(summary.totalPnl);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (!summary.dataComplete) ...[
          const Padding(
            padding: EdgeInsets.only(bottom: AppSpacing.sm),
            child: Text(
              'Some prices are currently unavailable — figures below may be partial.',
              style: TextStyle(color: AppColors.warning, fontSize: 12),
            ),
          ),
        ],
        KpiGrid(
          maxColumns: 4,
          cards: [
            KpiCard(
                label: 'Portfolio Value',
                value: _formatCurrency(summary.portfolioValue)),
            KpiCard(
                label: 'Total Invested',
                value: _formatCurrency(summary.totalInvested)),
            KpiCard(
              label: 'Cash Balance',
              value: summary.cashBalance != null
                  ? _formatCurrency(summary.cashBalance!)
                  : null,
            ),
            KpiCard(
                label: 'Holdings', value: summary.numberOfHoldings.toString()),
            KpiCard(
              label: 'Unrealized P&L',
              value: _formatCurrency(summary.unrealizedPnl),
              accentColor: pnlColor,
            ),
            KpiCard(
              label: 'Realized P&L',
              value: summary.realizedPnl != null
                  ? _formatCurrency(summary.realizedPnl!)
                  : null,
            ),
            KpiCard(
                label: 'Total P&L',
                value: _formatCurrency(summary.totalPnl),
                accentColor: pnlColor),
            KpiCard(
              label: 'Return %',
              value: '${summary.totalReturnPercent.toStringAsFixed(2)}%',
              accentColor: pnlColor,
            ),
          ],
        ),
      ],
    );
  }
}
