import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/period_filter_pills.dart';
import '../../../reports/domain/portfolio_report.dart';
import '../../../reports/presentation/providers/reports_provider.dart';
import '../../../reports/presentation/providers/reports_state.dart';
import '../../../reports/presentation/widgets/report_holdings_section.dart';
import '../widgets/dashboard_equity_curve_card.dart';
import '../widgets/dashboard_kpi_grid.dart';
import '../widgets/dashboard_market_overview_card.dart';
import '../widgets/dashboard_risk_overview_card.dart';

/// Dashboard -- restyle penuh mengikuti referensi visual Figma Make
/// (design-reference/), TAPI seluruh data berasal dari
/// `reportsNotifierProvider` (GET /reports/portfolio) yang SAMA
/// dipakai halaman Reports -- TIDAK ADA endpoint/provider baru dibuat
/// khusus untuk halaman ini. Metrik yang tidak tersedia (Daily P&L,
/// Max Drawdown, Sortino Ratio untuk portfolio riil) ditampilkan N/A
/// eksplisit, TIDAK PERNAH dikarang -- lihat DashboardKpiGrid/
/// DashboardRiskOverviewCard/DashboardEquityCurveCard untuk detail.
class DashboardPage extends ConsumerStatefulWidget {
  const DashboardPage({super.key});

  @override
  ConsumerState<DashboardPage> createState() => _DashboardPageState();
}

class _DashboardPageState extends ConsumerState<DashboardPage> {
  String _period = '1Y';

  @override
  void initState() {
    super.initState();
    // SAMA PERSIS pola ReportsPage -- fetch sekali setelah frame
    // pertama, BUKAN di build() (yang akan fetch berulang tiap
    // rebuild).
    WidgetsBinding.instance.addPostFrameCallback((_) => _fetch());
  }

  void _fetch() {
    final now = DateTime.now();
    DateTime? start;
    switch (_period) {
      case '1M':
        start = now.subtract(const Duration(days: 30));
      case '3M':
        start = now.subtract(const Duration(days: 90));
      case '1Y':
        start = now.subtract(const Duration(days: 365));
      case 'All':
        start = null;
    }
    ref
        .read(reportsNotifierProvider.notifier)
        .loadReport(start: start, end: start != null ? now : null);
  }

  void _onPeriodChanged(String period) {
    setState(() => _period = period);
    _fetch();
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(reportsNotifierProvider);

    return ColoredBox(
      color: AppColors.background,
      child: _buildBody(context, state),
    );
  }

  Widget _buildBody(BuildContext context, ReportsState state) {
    return switch (state) {
      ReportsInitial() ||
      ReportsLoading() =>
        const Center(child: CircularProgressIndicator()),
      ReportsSuccess(:final report) => _buildDashboard(context, report),
      ReportsEmpty() =>
        _EmptyPortfolioState(onAddHolding: () => context.go('/portfolio')),
      ReportsError(:final message) =>
        _ErrorState(message: message, onRetry: _fetch),
    };
  }

  Widget _buildDashboard(BuildContext context, PortfolioReport report) {
    return SingleChildScrollView(
      key: const Key('dashboardScrollView'),
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              const Text('PORTFOLIO OVERVIEW',
                  style: AppTypography.sectionLabel),
              const Spacer(),
              PeriodFilterPills(
                options: const ['1M', '3M', '1Y', 'All'],
                selected: _period,
                onSelected: _onPeriodChanged,
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.md),
          DashboardKpiGrid(
              summary: report.summary, risk: report.risk, quant: report.quant),
          const SizedBox(height: AppSpacing.xl),
          LayoutBuilder(
            builder: (context, constraints) {
              final isWide = constraints.maxWidth >= 900;
              final equityCard = const DashboardEquityCurveCard();
              final riskCard = DashboardRiskOverviewCard(
                  risk: report.risk, quant: report.quant);

              if (isWide) {
                return IntrinsicHeight(
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Expanded(flex: 2, child: equityCard),
                      const SizedBox(width: AppSpacing.lg),
                      Expanded(child: riskCard),
                    ],
                  ),
                );
              }
              return Column(
                children: [
                  equityCard,
                  const SizedBox(height: AppSpacing.lg),
                  riskCard
                ],
              );
            },
          ),
          const SizedBox(height: AppSpacing.xl),
          LayoutBuilder(
            builder: (context, constraints) {
              final isWide = constraints.maxWidth >= 900;
              final holdingsCard = _SectionCard(
                title: 'HOLDINGS',
                child: ReportHoldingsSection(holdings: report.holdings),
              );
              const marketOverviewCard = DashboardMarketOverviewCard();

              if (isWide) {
                return IntrinsicHeight(
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Expanded(flex: 2, child: holdingsCard),
                      const SizedBox(width: AppSpacing.lg),
                      Expanded(child: marketOverviewCard),
                    ],
                  ),
                );
              }
              return Column(
                children: [
                  holdingsCard,
                  const SizedBox(height: AppSpacing.lg),
                  marketOverviewCard
                ],
              );
            },
          ),
        ],
      ),
    );
  }
}

class _SectionCard extends StatelessWidget {
  final String title;
  final Widget child;

  const _SectionCard({required this.title, required this.child});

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
          Text(title, style: AppTypography.sectionLabel),
          const SizedBox(height: AppSpacing.md),
          child,
        ],
      ),
    );
  }
}

class _EmptyPortfolioState extends StatelessWidget {
  final VoidCallback onAddHolding;

  const _EmptyPortfolioState({required this.onAddHolding});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.xxl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.pie_chart_outline,
                size: 48, color: AppColors.textMuted),
            const SizedBox(height: AppSpacing.md),
            const Text(
              'You don\'t have any holdings yet',
              style: TextStyle(
                  color: AppColors.textPrimary,
                  fontSize: 16,
                  fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: AppSpacing.sm),
            const Text(
              'Add a holding to see your portfolio overview here.',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: AppSpacing.lg),
            FilledButton(
              key: const Key('dashboardAddHoldingButton'),
              onPressed: onAddHolding,
              child: const Text('Add Holding'),
            ),
          ],
        ),
      ),
    );
  }
}

class _ErrorState extends StatelessWidget {
  final String message;
  final VoidCallback onRetry;

  const _ErrorState({required this.message, required this.onRetry});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.xxl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.error_outline,
                size: 40, color: AppColors.negative),
            const SizedBox(height: AppSpacing.md),
            const Text(
              'Unable to load dashboard.',
              style: TextStyle(
                  color: AppColors.textPrimary, fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: AppSpacing.xs),
            Text(message,
                style: AppTypography.metricSubLabel,
                textAlign: TextAlign.center),
            const SizedBox(height: AppSpacing.lg),
            FilledButton(
              key: const Key('dashboardRetryButton'),
              onPressed: onRetry,
              child: const Text('Retry'),
            ),
          ],
        ),
      ),
    );
  }
}
