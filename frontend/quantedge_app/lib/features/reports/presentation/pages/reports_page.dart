import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/section_card.dart';
import '../../domain/portfolio_report.dart';
import '../providers/reports_provider.dart';
import '../providers/reports_state.dart';
import '../widgets/report_allocation_section.dart';
import '../widgets/report_holdings_section.dart';
import '../widgets/report_performance_section.dart';
import '../widgets/report_quant_section.dart';
import '../widgets/report_risk_section.dart';
import '../widgets/report_summary_card.dart';
import '../widgets/report_transactions_section.dart';

/// Reports -- restyled to match the established dark "fintech" design
/// system (SWFTLT visual reference), while `reportsNotifierProvider`
/// (GET /reports/portfolio, the SAME provider Dashboard/Portfolio
/// already use) is UNCHANGED. This is a real on-demand report, NOT a
/// report library -- QuantEdge has no persisted report history and no
/// PDF generation, so SWFTLT's report-list/"Generate PDF" concept was
/// NOT adapted here (no fake dates, file sizes, report IDs, or
/// download URLs). `ReportHoldingsSection`/`ReportAllocationSection`
/// are shared with Dashboard/Portfolio (already approved) and are
/// reused here UNCHANGED, only re-wrapped in the same `SectionCard`
/// used elsewhere on this page.
class ReportsPage extends ConsumerStatefulWidget {
  const ReportsPage({super.key});

  @override
  ConsumerState<ReportsPage> createState() => _ReportsPageState();
}

class _ReportsPageState extends ConsumerState<ReportsPage> {
  String _period = 'ALL';
  DateTime? _customStart;
  DateTime? _customEnd;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _fetch());
  }

  void _fetch() {
    ref.read(reportsNotifierProvider.notifier).loadReport(
          start: _period == 'Custom' ? _customStart : null,
          end: _period == 'Custom' ? _customEnd : null,
        );
  }

  Future<void> _onPeriodChanged(String? value) async {
    if (value == null) return;
    setState(() => _period = value);

    if (value == 'Custom') {
      final range = await showDateRangePicker(
        context: context,
        firstDate: DateTime(2000),
        lastDate: DateTime.now(),
      );
      if (range == null) {
        setState(() => _period = 'ALL');
        return;
      }
      setState(() {
        _customStart = range.start;
        _customEnd = range.end;
      });
    }
    _fetch();
  }

  void _onRefresh() {
    ref.read(reportsNotifierProvider.notifier).refresh();
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(reportsNotifierProvider);

    return ColoredBox(
      color: AppColors.background,
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.lg,
              AppSpacing.lg,
              AppSpacing.lg,
              AppSpacing.md,
            ),
            child: Row(
              children: [
                const Expanded(
                  child: Text(
                    'Portfolio report, generated on demand from real holdings and quant data.',
                    style: AppTypography.metricSubLabel,
                  ),
                ),
                const SizedBox(width: AppSpacing.lg),
                const Text('Period:', style: AppTypography.cardLabel),
                const SizedBox(width: AppSpacing.sm),
                DropdownButton<String>(
                  key: const Key('reportPeriodDropdown'),
                  value: _period,
                  underline: const SizedBox.shrink(),
                  dropdownColor: AppColors.surfaceElevated,
                  style: const TextStyle(
                      color: AppColors.textPrimary, fontSize: 13),
                  items: const [
                    DropdownMenuItem(
                        value: 'ALL', child: Text('ALL (Since Inception)')),
                    DropdownMenuItem(value: 'Custom', child: Text('Custom')),
                  ],
                  onChanged: _onPeriodChanged,
                ),
                const SizedBox(width: AppSpacing.sm),
                IconButton(
                  key: const Key('reportsRefreshButton'),
                  tooltip: 'Refresh',
                  onPressed: _onRefresh,
                  icon:
                      const Icon(Icons.refresh, color: AppColors.textSecondary),
                ),
              ],
            ),
          ),
          const Divider(color: AppColors.border, height: 1),
          Expanded(child: _buildBody(context, state)),
        ],
      ),
    );
  }

  Widget _buildBody(BuildContext context, ReportsState state) {
    return switch (state) {
      ReportsInitial() ||
      ReportsLoading() =>
        const Center(child: CircularProgressIndicator()),
      ReportsSuccess(:final report) => _buildReport(report),
      ReportsEmpty() => const Center(
          child: Padding(
            padding: EdgeInsets.all(AppSpacing.xxl),
            child: Text(
              'No report data available. Add holdings to your portfolio to generate a report.',
              style: AppTypography.metricSubLabel,
              textAlign: TextAlign.center,
            ),
          ),
        ),
      ReportsError(:final message) => Center(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.xxl),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.error_outline,
                    size: 40, color: AppColors.negative),
                const SizedBox(height: AppSpacing.md),
                const Text(
                  'Unable to load report.',
                  style: TextStyle(
                      color: AppColors.textPrimary,
                      fontWeight: FontWeight.w600),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: AppSpacing.xs),
                Text(message,
                    style: AppTypography.metricSubLabel,
                    textAlign: TextAlign.center),
                const SizedBox(height: AppSpacing.lg),
                FilledButton(onPressed: _fetch, child: const Text('Retry')),
              ],
            ),
          ),
        ),
    };
  }

  Widget _buildReport(PortfolioReport report) {
    // ListView (not SingleChildScrollView+Column): preserves the same
    // lazy off-screen building the page had before the redesign --
    // sections far below the fold aren't built until scrolled into
    // view, matching the original widget tree shape section-for-section.
    return ListView(
      key: const Key('reportsListView'),
      padding: const EdgeInsets.all(AppSpacing.lg),
      children: [
        SectionCard(
            title: 'Summary',
            child: ReportSummaryCard(summary: report.summary)),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
            title: 'Performance',
            child: ReportPerformanceSection(performance: report.performance)),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(title: 'Risk', child: ReportRiskSection(risk: report.risk)),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
            title: 'Quant Analytics',
            child: ReportQuantSection(quant: report.quant)),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
            title: 'Allocation',
            child: ReportAllocationSection(allocation: report.allocation)),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
            title: 'Holdings',
            child: ReportHoldingsSection(holdings: report.holdings)),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'Transactions',
          child: ReportTransactionsSection(transactions: report.transactions),
        ),
      ],
    );
  }
}
