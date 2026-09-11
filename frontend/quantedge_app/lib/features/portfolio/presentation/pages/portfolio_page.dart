import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../../core/widgets/kpi_grid.dart';
import '../../../../core/widgets/section_card.dart';
import '../../../reports/domain/portfolio_report.dart';
import '../../../reports/presentation/providers/reports_provider.dart';
import '../../../reports/presentation/providers/reports_state.dart';
import '../../../reports/presentation/widgets/report_allocation_section.dart';
import '../../domain/holding.dart';
import '../providers/portfolio_provider.dart';
import '../widgets/add_holding_dialog.dart';
import '../widgets/portfolio_holdings_table.dart';
import '../widgets/portfolio_performance_card.dart';
import '../widgets/portfolio_risk_metrics_card.dart';

/// Portfolio -- restyled to match the Dashboard redesign's dark
/// "fintech" design system (design-reference/), while `portfolioProvider`
/// (raw `Holding` list -- add/delete) REMAINS the source of truth for
/// the page's own loading/empty/error state and every action. It is
/// NOT replaced by `reportsNotifierProvider` -- that provider (SAME one
/// Dashboard/Reports already use, no new endpoint) is only read
/// alongside it to enrich the page with real portfolio value, P&L,
/// performance, risk, and allocation, matched to holdings by symbol.
/// If report data isn't available yet (loading/error), the holdings
/// CRUD list still renders and works -- analytics degrade to an
/// explicit loading/unavailable note instead of blocking the page.
class PortfolioPage extends ConsumerStatefulWidget {
  const PortfolioPage({super.key});

  @override
  ConsumerState<PortfolioPage> createState() => _PortfolioPageState();
}

class _PortfolioPageState extends ConsumerState<PortfolioPage> {
  @override
  void initState() {
    super.initState();
    // SAME pattern as DashboardPage -- fetch once after first frame, not
    // in build(). Full-history report (no start/end) since Portfolio is
    // a holdings-management view, not a period-based performance view
    // (unlike Dashboard, which has period filter pills).
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(reportsNotifierProvider.notifier).loadReport();
    });
  }

  @override
  Widget build(BuildContext context) {
    final portfolioAsync = ref.watch(portfolioProvider);

    return ColoredBox(
      color: AppColors.background,
      child: portfolioAsync.when(
        data: (holdings) => holdings.isEmpty
            ? const _EmptyPortfolioState()
            : _PortfolioBody(holdings: holdings),
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, stack) => _ErrorState(
          message: '$error',
          onRetry: () => ref.invalidate(portfolioProvider),
        ),
      ),
    );
  }
}

class _PortfolioBody extends ConsumerWidget {
  final List<Holding> holdings;

  const _PortfolioBody({required this.holdings});

  Future<void> _deleteHolding(
      BuildContext context, WidgetRef ref, Holding holding) async {
    try {
      await ref.read(portfolioProvider.notifier).deleteHolding(holding.id);
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Failed to delete ${holding.symbol}: $e')),
        );
      }
    }
  }

  void _openAddHoldingDialog(BuildContext context) {
    showDialog(
        context: context, builder: (context) => const AddHoldingDialog());
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final reportsState = ref.watch(reportsNotifierProvider);
    final report = switch (reportsState) {
      ReportsSuccess(:final report) => report,
      _ => null,
    };

    return SingleChildScrollView(
      key: const Key('portfolioScrollView'),
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              const Expanded(
                child: Text(
                  'Manage your holdings and track real portfolio value, performance, and risk.',
                  style: AppTypography.metricSubLabel,
                ),
              ),
              const SizedBox(width: AppSpacing.lg),
              FilledButton.icon(
                key: const Key('portfolioAddHoldingButton'),
                onPressed: () => _openAddHoldingDialog(context),
                icon: const Icon(Icons.add, size: 18),
                label: const Text('Add Holding'),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.xl),
          _AnalyticsSection(reportsState: reportsState, report: report),
          const SizedBox(height: AppSpacing.xl),
          _PortfolioTabsSection(
            holdings: holdings,
            report: report,
            onDelete: (holding) => _deleteHolding(context, ref, holding),
          ),
        ],
      ),
    );
  }
}

/// Tabbed main content (Holdings/Performance/Risk/Benchmark) with a
/// persistent Allocation panel -- matches SWFTLT `Portfolio.tsx`'s
/// tabbed layout instead of stacking every section vertically. Reuses
/// the EXACT SAME widgets/data (`PortfolioHoldingsTable`,
/// `PortfolioPerformanceCard`, `PortfolioRiskMetricsCard`,
/// `ReportAllocationSection`) that the previous stacked layout used --
/// no new provider, no new data source. Benchmark has no backing data
/// anywhere in the backend (no historical SPY comparison endpoint), so
/// its tab shows an explicit, honestly-worded unavailable state
/// instead of fabricating Alpha/Beta/correlation/monthly bars.
class _PortfolioTabsSection extends StatefulWidget {
  final List<Holding> holdings;
  final PortfolioReport? report;
  final ValueChanged<Holding> onDelete;

  const _PortfolioTabsSection({
    required this.holdings,
    required this.report,
    required this.onDelete,
  });

  @override
  State<_PortfolioTabsSection> createState() => _PortfolioTabsSectionState();
}

const _kPortfolioTabLabels = ['Holdings', 'Performance', 'Risk', 'Benchmark'];

class _PortfolioTabsSectionState extends State<_PortfolioTabsSection> {
  int _tabIndex = 0;

  @override
  Widget build(BuildContext context) {
    final report = widget.report;

    final Widget tabContent = switch (_tabIndex) {
      0 => SectionCard(
          title: 'HOLDINGS',
          trailing: Text(
            '${widget.holdings.length} position${widget.holdings.length == 1 ? '' : 's'}',
            style: AppTypography.metricSubLabel,
          ),
          child: PortfolioHoldingsTable(
            holdings: widget.holdings,
            enrichment: report?.holdings,
            onDelete: widget.onDelete,
          ),
        ),
      1 => SectionCard(
          title: 'PERFORMANCE',
          child: report != null
              ? PortfolioPerformanceCard(
                  period: report.period, performance: report.performance)
              : const _TabUnavailableNote(
                  message: 'Performance data is still loading or unavailable.'),
        ),
      2 => SectionCard(
          title: 'RISK METRICS',
          child: report != null
              ? PortfolioRiskMetricsCard(risk: report.risk, quant: report.quant)
              : const _TabUnavailableNote(
                  message: 'Risk metrics are still loading or unavailable.'),
        ),
      _ => const SectionCard(
          title: 'BENCHMARK',
          child: _BenchmarkUnavailableState(),
        ),
    };

    final tabs = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Container(
          decoration: const BoxDecoration(
            border: Border(bottom: BorderSide(color: AppColors.border)),
          ),
          child: SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(
              children: [
                for (var i = 0; i < _kPortfolioTabLabels.length; i++)
                  _PortfolioTabButton(
                    key: ValueKey('portfolioTab_${_kPortfolioTabLabels[i]}'),
                    label: _kPortfolioTabLabels[i],
                    isSelected: i == _tabIndex,
                    onTap: () => setState(() => _tabIndex = i),
                  ),
              ],
            ),
          ),
        ),
        const SizedBox(height: AppSpacing.lg),
        tabContent,
      ],
    );

    final allocationPanel = report != null && report.allocation.isNotEmpty
        ? SectionCard(
            title: 'ALLOCATION',
            child: ReportAllocationSection(allocation: report.allocation),
          )
        : null;

    return LayoutBuilder(
      builder: (context, constraints) {
        final isWide = constraints.maxWidth >= 900;

        if (!isWide || allocationPanel == null) {
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              tabs,
              if (allocationPanel != null) ...[
                const SizedBox(height: AppSpacing.xl),
                allocationPanel,
              ],
            ],
          );
        }

        return Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(flex: 2, child: tabs),
            const SizedBox(width: AppSpacing.lg),
            SizedBox(width: 300, child: allocationPanel),
          ],
        );
      },
    );
  }
}

/// Tab selector button -- styled like `TabBar`'s look elsewhere in the
/// app (Portfolio Theory, Risk Analytics), but implemented as a plain
/// button (not `TabBar`/`TabBarView`) so the selected tab's content
/// sizes naturally within the page's existing outer
/// `SingleChildScrollView`, instead of needing a hard-coded height for
/// a `TabBarView` (which requires bounded height and would either
/// clip tall content or force an arbitrary/nested scroll region).
class _PortfolioTabButton extends StatelessWidget {
  final String label;
  final bool isSelected;
  final VoidCallback onTap;

  const _PortfolioTabButton({
    super.key,
    required this.label,
    required this.isSelected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(
            horizontal: AppSpacing.md, vertical: AppSpacing.sm),
        decoration: BoxDecoration(
          border: Border(
            bottom: BorderSide(
              color: isSelected ? AppColors.accentBlue : Colors.transparent,
              width: 2,
            ),
          ),
        ),
        child: Text(
          label,
          style: TextStyle(
            fontSize: 12,
            fontWeight: isSelected ? FontWeight.w600 : FontWeight.w400,
            color: isSelected ? AppColors.textPrimary : AppColors.textSecondary,
          ),
        ),
      ),
    );
  }
}

class _TabUnavailableNote extends StatelessWidget {
  final String message;

  const _TabUnavailableNote({required this.message});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        const SizedBox(
          height: 14,
          width: 14,
          child: CircularProgressIndicator(strokeWidth: 2),
        ),
        const SizedBox(width: AppSpacing.sm),
        Expanded(
          child: Text(message, style: AppTypography.metricSubLabel),
        ),
      ],
    );
  }
}

/// Honest, non-error unavailable state for the Benchmark tab -- SWFTLT
/// shows a portfolio-vs-SPY comparison (monthly bars, cumulative
/// chart, Alpha/Beta/correlation), but QuantEdge's backend has no
/// historical benchmark data source for a live portfolio. Styled like
/// a normal informational state (info icon, muted text), NOT like an
/// error, since nothing actually failed -- the feature's data source
/// simply doesn't exist yet.
class _BenchmarkUnavailableState extends StatelessWidget {
  const _BenchmarkUnavailableState();

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.xl),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.show_chart, size: 32, color: AppColors.textMuted),
          const SizedBox(height: AppSpacing.md),
          const Text(
            'Benchmark comparison unavailable',
            style: TextStyle(
              color: AppColors.textPrimary,
              fontSize: 14,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: AppSpacing.xs),
          const Text(
            'Historical benchmark data is not currently provided by the '
            'portfolio data source.',
            style: AppTypography.metricSubLabel,
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }
}

/// KPI/performance/risk sections -- driven by `reportsNotifierProvider`
/// state independently of the holdings CRUD list above, so a slow/failed
/// report fetch never blocks holdings management.
class _AnalyticsSection extends StatelessWidget {
  final ReportsState reportsState;
  final PortfolioReport? report;

  const _AnalyticsSection({required this.reportsState, required this.report});

  @override
  Widget build(BuildContext context) {
    if (report != null) {
      return _AnalyticsContent(report: report!);
    }

    return switch (reportsState) {
      ReportsError(:final message) => SectionCard(
          title: 'PORTFOLIO ANALYTICS',
          child: Row(
            children: [
              const Icon(Icons.info_outline,
                  size: 16, color: AppColors.textMuted),
              const SizedBox(width: AppSpacing.sm),
              Expanded(
                child: Text('Analytics unavailable: $message',
                    style: AppTypography.metricSubLabel),
              ),
            ],
          ),
        ),
      _ => const SectionCard(
          title: 'PORTFOLIO ANALYTICS',
          child: Row(
            children: [
              SizedBox(
                height: 14,
                width: 14,
                child: CircularProgressIndicator(strokeWidth: 2),
              ),
              SizedBox(width: AppSpacing.sm),
              Text('Loading portfolio analytics...',
                  style: AppTypography.metricSubLabel),
            ],
          ),
        ),
    };
  }
}

class _AnalyticsContent extends StatelessWidget {
  final PortfolioReport report;

  const _AnalyticsContent({required this.report});

  @override
  Widget build(BuildContext context) {
    final summary = report.summary;

    // Performance/Risk detail moved into the Holdings/Performance/Risk/
    // Benchmark tabs below (see `_PortfolioTabsSection`) -- only the
    // top-level KPI summary stays here, always visible regardless of
    // which tab is selected.
    return KpiGrid(
      cards: [
        KpiCard(
          label: 'Portfolio Value',
          value: '\$${summary.portfolioValue.toStringAsFixed(2)}',
          subLabel: '${summary.numberOfHoldings} holding(s)',
          accentColor: AppColors.accentBlue,
        ),
        KpiCard(
          label: 'Total Invested',
          value: '\$${summary.totalInvested.toStringAsFixed(2)}',
          subLabel: 'Cost basis',
          accentColor: AppColors.accentPurple,
        ),
        KpiCard(
          label: 'Total P&L',
          value:
              '${summary.totalPnl >= 0 ? '+' : '-'}\$${summary.totalPnl.abs().toStringAsFixed(2)}',
          subLabel: 'Unrealized + realized',
          accentColor: AppColors.deltaColor(summary.totalPnl),
        ),
        KpiCard(
          label: 'Total Return',
          value: '${summary.totalReturnPercent >= 0 ? '+' : ''}'
              '${summary.totalReturnPercent.toStringAsFixed(2)}%',
          subLabel: 'Since inception',
          accentColor: AppColors.deltaColor(summary.totalReturnPercent),
        ),
      ],
    );
  }
}

class _EmptyPortfolioState extends StatelessWidget {
  const _EmptyPortfolioState();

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
              'Add your first holding to start tracking your portfolio.',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: AppSpacing.lg),
            Builder(
              builder: (context) => FilledButton.icon(
                key: const Key('portfolioEmptyAddHoldingButton'),
                onPressed: () => showDialog(
                  context: context,
                  builder: (context) => const AddHoldingDialog(),
                ),
                icon: const Icon(Icons.add, size: 18),
                label: const Text('Add Holding'),
              ),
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
              'Unable to load portfolio.',
              style: TextStyle(
                  color: AppColors.textPrimary, fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: AppSpacing.xs),
            Text(message,
                style: AppTypography.metricSubLabel,
                textAlign: TextAlign.center),
            const SizedBox(height: AppSpacing.lg),
            FilledButton(
              key: const Key('portfolioRetryButton'),
              onPressed: onRetry,
              child: const Text('Retry'),
            ),
          ],
        ),
      ),
    );
  }
}
