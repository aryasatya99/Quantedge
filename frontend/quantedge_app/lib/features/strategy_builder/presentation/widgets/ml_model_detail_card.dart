import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../domain/ml_model_detail.dart';

/// Kartu ringkas metrik evaluasi untuk model ML yang SEDANG dipilih di
/// Strategy Builder (ML_SIGNAL/ML_PROBABILITY) -- ditampilkan di BAWAH
/// picker model, TIDAK di dalam setiap item dropdown (lihat brief
/// task: "prefer a compact expandable/selected-model detail card
/// rather than displaying a large amount of information inside every
/// dropdown item"). Metrik null (record lama tanpa metrik) TIDAK
/// PERNAH ditampilkan sebagai 0% -- selalu "N/A" secara eksplisit.
class MLModelDetailCard extends StatelessWidget {
  final AsyncValue<MLModelDetail> detailAsync;
  final VoidCallback? onRetry;
  final Key? loadingKey;
  final Key? errorKey;
  final Key? retryButtonKey;
  final Key? contentKey;

  const MLModelDetailCard({
    super.key,
    required this.detailAsync,
    this.onRetry,
    this.loadingKey,
    this.errorKey,
    this.retryButtonKey,
    this.contentKey,
  });

  @override
  Widget build(BuildContext context) {
    return detailAsync.when(
      loading: () => Padding(
        padding: const EdgeInsets.only(top: AppSpacing.sm),
        child: Text(
          'Loading model details...',
          key: loadingKey,
          style: AppTypography.metricSubLabel,
        ),
      ),
      error: (error, stackTrace) => Padding(
        padding: const EdgeInsets.only(top: AppSpacing.sm),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              'Unable to load model details.',
              key: errorKey,
              style: const TextStyle(color: AppColors.negative, fontSize: 12),
            ),
            TextButton(
                key: retryButtonKey,
                onPressed: onRetry,
                child: const Text('Retry')),
          ],
        ),
      ),
      data: (detail) => Padding(
        key: contentKey,
        padding: const EdgeInsets.only(top: AppSpacing.sm),
        child: Container(
          decoration: BoxDecoration(
            color: AppColors.surface,
            border: Border.all(color: AppColors.border),
            borderRadius: BorderRadius.circular(8),
          ),
          padding: const EdgeInsets.all(AppSpacing.md),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              const Text('MODEL', style: AppTypography.sectionLabel),
              const SizedBox(height: 2),
              Text(detail.modelName,
                  style: AppTypography.metricValue.copyWith(fontSize: 13)),
              const SizedBox(height: AppSpacing.sm),
              const Text('PERFORMANCE', style: AppTypography.sectionLabel),
              _metricRow('Accuracy', detail.accuracy),
              _metricRow('Precision', detail.precision),
              _metricRow('Recall', detail.recall),
              _metricRow('F1 Score', detail.f1),
              _metricRow('ROC-AUC', detail.rocAuc),
              const SizedBox(height: AppSpacing.sm),
              const Text('PARAMETERS', style: AppTypography.sectionLabel),
              _thresholdRow('Buy threshold', detail.buyThreshold),
              _thresholdRow('Sell threshold', detail.sellThreshold),
            ],
          ),
        ),
      ),
    );
  }

  Widget _metricRow(String label, double? value) {
    return MetricRow(
      label: label,
      value: value == null ? null : '${(value * 100).toStringAsFixed(0)}%',
    );
  }

  Widget _thresholdRow(String label, double value) {
    return MetricRow(label: label, value: value.toStringAsFixed(2));
  }
}
