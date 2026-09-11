import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';

/// "Portfolio Equity Curve" card di referensi visual Figma Make butuh
/// deret nilai portfolio HARIAN dari waktu ke waktu -- backend TIDAK
/// menyimpan riwayat ini untuk portfolio riil (lihat
/// ReportPerformance.note di portfolio_report.dart: "backend belum
/// menyimpan riwayat nilai portfolio historis"). Bikin chart palsu
/// dari satu angka snapshot (mis. garis lurus/interpolasi) akan
/// menyesatkan user mengira ini data historis asli -- DILARANG oleh
/// aturan "never fabricate equity curves".
///
/// Card ini menampilkan status "belum tersedia" secara eksplisit,
/// BUKAN chart. `EquityCurveChart` (dipakai Backtesting/Strategy
/// Builder) TETAP dipertahankan apa adanya untuk hasil backtest --
/// TIDAK dipakai di sini karena akan mencampur data simulasi backtest
/// dengan tampilan yang seolah-olah riwayat portfolio riil.
class DashboardEquityCurveCard extends StatelessWidget {
  const DashboardEquityCurveCard({super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      key: const Key('dashboardEquityCurveUnavailable'),
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(color: AppColors.border),
        borderRadius: BorderRadius.circular(10),
      ),
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('PORTFOLIO EQUITY CURVE',
              style: AppTypography.sectionLabel),
          const SizedBox(height: AppSpacing.xl),
          const SizedBox(
            height: 220,
            child: Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(Icons.show_chart, size: 32, color: AppColors.textMuted),
                  SizedBox(height: AppSpacing.sm),
                  Text(
                    'Daily portfolio value history is not tracked yet',
                    style: TextStyle(
                        color: AppColors.textSecondary,
                        fontSize: 13,
                        fontWeight: FontWeight.w600),
                  ),
                  SizedBox(height: 4),
                  Text(
                    'This chart will appear once historical portfolio value snapshots are available.',
                    style: AppTypography.metricSubLabel,
                    textAlign: TextAlign.center,
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
