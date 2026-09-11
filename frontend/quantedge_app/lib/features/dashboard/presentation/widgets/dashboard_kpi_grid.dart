import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../reports/domain/portfolio_report.dart';

/// Grid KPI card Dashboard -- HANYA menampilkan metrik yang BENAR-BENAR
/// ada di `PortfolioReport` (GET /reports/portfolio, sumber data yang
/// SAMA dipakai halaman Reports, TIDAK ADA endpoint baru).
///
/// Beberapa card di referensi visual (Daily P&L "Today", Max Drawdown)
/// TIDAK punya padanan data live-portfolio di backend saat ini --
/// backend hanya menyimpan Max Drawdown untuk hasil BACKTEST/simulasi
/// strategi (BacktestResult), BUKAN untuk portfolio riil yang sedang
/// berjalan (tidak ada riwayat nilai portfolio harian yang tersimpan).
/// Card tersebut TETAP ditampilkan (supaya user tahu metrik ini
/// memang ada di produk) tapi nilainya EKSPLISIT "N/A" dengan
/// penjelasan singkat -- TIDAK PERNAH diisi angka dari BacktestResult
/// atau dikarang.
class DashboardKpiGrid extends StatelessWidget {
  final ReportSummary summary;
  final ReportRisk risk;
  final ReportQuant quant;

  const DashboardKpiGrid({
    super.key,
    required this.summary,
    required this.risk,
    required this.quant,
  });

  @override
  Widget build(BuildContext context) {
    final cards = <Widget>[
      KpiCard(
        label: 'Portfolio Value',
        value: '\$${summary.portfolioValue.toStringAsFixed(2)}',
        subLabel: '${summary.numberOfHoldings} holding(s)',
        accentColor: AppColors.accentBlue,
      ),
      KpiCard(
        label: 'Total Return',
        value: '${summary.totalReturnPercent >= 0 ? '+' : ''}'
            '${summary.totalReturnPercent.toStringAsFixed(2)}%',
        subLabel: 'Since inception',
        accentColor: AppColors.deltaColor(summary.totalReturnPercent),
      ),
      KpiCard(
        label: 'Total P&L',
        value:
            '${summary.totalPnl >= 0 ? '+' : '-'}\$${summary.totalPnl.abs().toStringAsFixed(2)}',
        subLabel: 'Unrealized + realized',
        accentColor: AppColors.deltaColor(summary.totalPnl),
      ),
      KpiCard(
        label: 'Sharpe Ratio',
        value: risk.sharpeRatio?.toStringAsFixed(2),
        subLabel: risk.sharpeRatio == null
            ? risk.unavailableNote
            : 'Risk-adjusted return',
        accentColor: AppColors.accentBlue,
        tooltip:
            'From GET /reports/portfolio -- annualized, requires enough return history.',
      ),
      KpiCard(
        label: 'Max Drawdown',
        value: null,
        subLabel:
            'Not tracked for live portfolios yet (only available for backtest results)',
        accentColor: AppColors.negative,
        tooltip:
            'Requires daily portfolio value history, which is not stored yet.',
      ),
      KpiCard(
        label: 'Beta',
        value: quant.beta?.toStringAsFixed(2),
        subLabel: quant.beta == null ? quant.unavailableNote : 'vs benchmark',
        accentColor: AppColors.accentPurple,
      ),
    ];

    return LayoutBuilder(
      builder: (context, constraints) {
        final columns = constraints.maxWidth >= 1100
            ? 6
            : (constraints.maxWidth >= 640 ? 3 : 1);
        final gap = AppSpacing.md;
        final cardWidth =
            (constraints.maxWidth - gap * (columns - 1)) / columns;

        return Wrap(
          spacing: gap,
          runSpacing: gap,
          children: cards
              .map((card) => SizedBox(width: cardWidth, child: card))
              .toList(),
        );
      },
    );
  }
}
