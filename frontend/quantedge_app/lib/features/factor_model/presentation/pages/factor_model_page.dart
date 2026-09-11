import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../../core/widgets/kpi_grid.dart';
import '../../../../core/widgets/section_card.dart';
import '../../domain/factor_model.dart';
import '../providers/factor_model_provider.dart';
import '../providers/factor_model_state.dart';
import '../widgets/factor_exposure_card.dart';

/// Factor Model -- restyled to match the Dashboard/Portfolio/Watchlist/
/// Risk Analytics/Backtesting/Portfolio Theory redesign's dark
/// "fintech" design system, while `factorModelNotifierProvider` (GET
/// factor-model analysis) is UNCHANGED. Implements ONLY the fields the
/// backend actually returns per `FactorExposure`: factor name,
/// exposure, contribution, status, reason -- t-stat/p-value/
/// significance/historical factor-return series/per-asset exposure are
/// NOT available from this endpoint and are never fabricated here.
class FactorModelPage extends ConsumerStatefulWidget {
  const FactorModelPage({super.key});

  @override
  ConsumerState<FactorModelPage> createState() => _FactorModelPageState();
}

class _FactorModelPageState extends ConsumerState<FactorModelPage> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _fetch());
  }

  void _fetch() {
    ref.read(factorModelNotifierProvider.notifier).loadAnalysis();
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(factorModelNotifierProvider);

    return ColoredBox(
      color: AppColors.background,
      child: _buildBody(context, state),
    );
  }

  Widget _buildBody(BuildContext context, FactorModelState state) {
    return switch (state) {
      FactorModelInitial() ||
      FactorModelLoading() =>
        const Center(child: CircularProgressIndicator()),
      FactorModelSuccess(:final result) => _buildResult(context, result),
      FactorModelEmpty() => const Center(
          child: Padding(
            padding: EdgeInsets.all(AppSpacing.xxl),
            child: Text(
              'No factor data available.',
              style: AppTypography.metricSubLabel,
              textAlign: TextAlign.center,
            ),
          ),
        ),
      FactorModelError(:final message) => Center(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.xxl),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.error_outline,
                    size: 40, color: AppColors.negative),
                const SizedBox(height: AppSpacing.md),
                const Text(
                  'Unable to load factor model.',
                  style: TextStyle(
                      color: AppColors.textPrimary,
                      fontWeight: FontWeight.w600),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: AppSpacing.xs),
                Text(
                  message,
                  style: AppTypography.metricSubLabel,
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: AppSpacing.lg),
                FilledButton(onPressed: _fetch, child: const Text('Retry')),
              ],
            ),
          ),
        ),
    };
  }

  Widget _buildResult(BuildContext context, FactorModelResult result) {
    return SingleChildScrollView(
      key: const Key('factorModelListView'),
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              const Expanded(
                child: Text(
                  'Generic factor exposure based on real portfolio holdings.',
                  style: AppTypography.metricSubLabel,
                ),
              ),
              const SizedBox(width: AppSpacing.lg),
              IconButton(
                key: const Key('factorModelRefreshButton'),
                tooltip: 'Refresh',
                onPressed: _fetch,
                icon: const Icon(Icons.refresh, color: AppColors.textSecondary),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.lg),
          KpiGrid(
            maxColumns: 2,
            cards: [
              KpiCard(
                label: 'Portfolio Value',
                value: '\$${result.portfolioValue.toStringAsFixed(2)}',
                accentColor: AppColors.accentBlue,
              ),
              KpiCard(
                label: 'Total Factor Contribution',
                value: result.totalFactorContribution.toStringAsFixed(4),
                accentColor:
                    AppColors.deltaColor(result.totalFactorContribution),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.xl),
          SectionCard(
            title: 'FACTOR EXPOSURE',
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (var i = 0; i < result.factors.length; i++) ...[
                  if (i > 0) const SizedBox(height: AppSpacing.sm),
                  FactorExposureCard(factor: result.factors[i]),
                ],
              ],
            ),
          ),
          const SizedBox(height: AppSpacing.md),
          Text(result.explanation, style: AppTypography.metricSubLabel),
        ],
      ),
    );
  }
}
