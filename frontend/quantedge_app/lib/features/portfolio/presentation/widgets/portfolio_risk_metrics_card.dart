import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../reports/domain/portfolio_report.dart';

/// Portfolio risk snapshot -- only fields that actually exist on
/// `ReportRisk`/`ReportQuant` (GET /reports/portfolio, the same
/// provider Dashboard/Reports already use). Unlike Dashboard's Risk
/// Overview (VaR/Volatility/Alpha/Sortino, performance-oriented), this
/// card leads with Beta alongside VaR/Volatility/Sharpe -- Portfolio is
/// a holdings-management page, so market exposure is the more relevant
/// framing here.
class PortfolioRiskMetricsCard extends StatelessWidget {
  final ReportRisk risk;
  final ReportQuant quant;

  const PortfolioRiskMetricsCard(
      {super.key, required this.risk, required this.quant});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        MetricRow(
          label: 'Value at Risk (95%)',
          value: risk.valueAtRisk95 != null
              ? '-\$${risk.valueAtRisk95!.abs().toStringAsFixed(2)}'
              : null,
          subLabel:
              risk.valueAtRisk95 == null ? risk.unavailableNote : '1-day VaR',
          valueColor: AppColors.negative,
        ),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
          label: 'Volatility (Ann.)',
          value: risk.volatility != null
              ? '${(risk.volatility! * 100).toStringAsFixed(1)}%'
              : null,
          subLabel:
              risk.volatility == null ? risk.unavailableNote : 'Annualized',
          valueColor: AppColors.warning,
        ),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
          label: 'Beta',
          value: quant.beta?.toStringAsFixed(2),
          subLabel: quant.beta == null ? quant.unavailableNote : 'vs benchmark',
        ),
        const Divider(color: AppColors.border, height: 24),
        MetricRow(
          label: 'Sharpe Ratio',
          value: risk.sharpeRatio?.toStringAsFixed(2),
          subLabel: risk.sharpeRatio == null
              ? risk.unavailableNote
              : 'Risk-adjusted return',
        ),
      ],
    );
  }
}
