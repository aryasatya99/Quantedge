import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../../core/widgets/kpi_grid.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../domain/prediction_result.dart';
import '../providers/ml_provider.dart';

/// Klasifikasi arah harga (naik/turun) via XGBoost -- data flow
/// UNCHANGED, only visuals restyled to match the established dark
/// "fintech" design system (SWFTLT visual reference).
class ClassificationTab extends ConsumerStatefulWidget {
  const ClassificationTab({super.key});

  @override
  ConsumerState<ClassificationTab> createState() => _ClassificationTabState();
}

class _ClassificationTabState extends ConsumerState<ClassificationTab> {
  bool _isLoading = false;
  PredictionResult? _result;
  String? _error;

  Future<void> _train() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final repository = ref.read(mlRepositoryProvider);
      final prices = repository.generateSyntheticPrices(numDays: 500);
      final result = await repository.predictDirection(prices: prices);
      setState(() => _result = result);
    } catch (e) {
      setState(() => _error = 'Failed to train model: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 800),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text(
              'Price-direction classification (up/down) using XGBoost, trained with a '
              'chronological train/test split to prevent data leakage. Demo data only -- '
              'this endpoint has no historical symbol picker.',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: AppSpacing.lg),
            FilledButton(
              key: const Key('classificationTrainButton'),
              onPressed: _isLoading ? null : _train,
              child: _isLoading
                  ? const SizedBox(
                      height: 20,
                      width: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Train & Evaluate Model'),
            ),
            if (_error != null) ...[
              const SizedBox(height: AppSpacing.lg),
              Container(
                padding: const EdgeInsets.symmetric(
                    horizontal: AppSpacing.md, vertical: AppSpacing.sm),
                decoration: BoxDecoration(
                  color: AppColors.negative.withValues(alpha: 0.08),
                  border: const Border(
                      left: BorderSide(color: AppColors.negative, width: 3)),
                  borderRadius: BorderRadius.circular(4),
                ),
                child: Text(_error!,
                    style: const TextStyle(
                        color: AppColors.negative, fontSize: 12)),
              ),
            ],
            if (_result != null) ...[
              const SizedBox(height: AppSpacing.lg),
              _buildResultSection(context, _result!),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildResultSection(BuildContext context, PredictionResult result) {
    final beatsBaseline = result.accuracy > result.baselineAccuracy;
    final isUp = result.latestPrediction == 1;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionCard(
          title: 'NEXT-DAY PREDICTION',
          child: Row(
            children: [
              Icon(
                isUp ? Icons.trending_up : Icons.trending_down,
                color: isUp ? AppColors.positive : AppColors.negative,
                size: 32,
              ),
              const SizedBox(width: AppSpacing.sm),
              Text(
                isUp ? 'UP' : 'DOWN',
                style: AppTypography.kpiValue.copyWith(
                  color: isUp ? AppColors.positive : AppColors.negative,
                ),
              ),
              const Spacer(),
              Text(
                '${(result.latestPredictionProbability * 100).toStringAsFixed(1)}% confidence',
                style: AppTypography.metricSubLabel,
              ),
            ],
          ),
        ),
        const SizedBox(height: AppSpacing.lg),
        KpiGrid(
          maxColumns: 4,
          cards: [
            KpiCard(
              label: 'Accuracy',
              value: '${(result.accuracy * 100).toStringAsFixed(1)}%',
              accentColor:
                  beatsBaseline ? AppColors.positive : AppColors.negative,
              subLabel:
                  beatsBaseline ? 'Beats baseline' : 'Does not beat baseline',
            ),
            KpiCard(
              label: 'Baseline (Majority Class)',
              value: '${(result.baselineAccuracy * 100).toStringAsFixed(1)}%',
              accentColor: AppColors.accentBlue,
            ),
            KpiCard(
              label: 'Precision',
              value: '${(result.precision * 100).toStringAsFixed(1)}%',
              accentColor: AppColors.accentBlue,
            ),
            KpiCard(
              label: 'Recall',
              value: '${(result.recall * 100).toStringAsFixed(1)}%',
              accentColor: AppColors.accentBlue,
            ),
          ],
        ),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'MODEL EVALUATION',
          child: MetricRow(
            label: 'Train / Test Size',
            value: '${result.trainSize} / ${result.testSize}',
          ),
        ),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'FEATURE IMPORTANCE',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: _sortedFeatures(result.featureImportance)
                .map((entry) => Padding(
                      padding: const EdgeInsets.only(bottom: AppSpacing.md),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text(entry.key, style: AppTypography.cardLabel),
                              Text(
                                '${(entry.value * 100).toStringAsFixed(1)}%',
                                style: const TextStyle(
                                    fontFamily: 'monospace',
                                    fontSize: 12,
                                    color: AppColors.textSecondary),
                              ),
                            ],
                          ),
                          const SizedBox(height: AppSpacing.xs),
                          ClipRRect(
                            borderRadius: BorderRadius.circular(3),
                            child: LinearProgressIndicator(
                              value: entry.value,
                              minHeight: 6,
                              backgroundColor: AppColors.surfaceElevated,
                              valueColor: const AlwaysStoppedAnimation(
                                  AppColors.accentBlue),
                            ),
                          ),
                        ],
                      ),
                    ))
                .toList(),
          ),
        ),
      ],
    );
  }

  List<MapEntry<String, double>> _sortedFeatures(Map<String, double> features) {
    final entries = features.entries.toList();
    entries.sort((a, b) => b.value.compareTo(a.value));
    return entries;
  }
}
