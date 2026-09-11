import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/factor_model.dart';

/// Satu kartu factor: nama, status, exposure, contribution -- kalau
/// unavailable, tampilkan "Data unavailable" + alasan dari backend
/// (TIDAK PERNAH angka yang dikarang).
class FactorExposureCard extends StatelessWidget {
  final FactorExposure factor;

  const FactorExposureCard({super.key, required this.factor});

  @override
  Widget build(BuildContext context) {
    final isAvailable = factor.status == FactorStatus.available;

    return Container(
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: AppColors.surfaceElevated,
        border: Border.all(color: AppColors.border),
        borderRadius: BorderRadius.circular(8),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(factor.name,
                  style: AppTypography.metricValue.copyWith(fontSize: 14)),
              _StatusChip(isAvailable: isAvailable),
            ],
          ),
          const SizedBox(height: AppSpacing.sm),
          if (isAvailable) ...[
            _ExposureBar(exposure: factor.exposure!),
            const SizedBox(height: AppSpacing.sm),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text('Exposure: ${factor.exposure!.toStringAsFixed(3)}',
                    style: AppTypography.metricSubLabel),
                Text('Contribution: ${factor.contribution!.toStringAsFixed(4)}',
                    style: AppTypography.metricSubLabel),
              ],
            ),
          ] else
            Text(
              'Data unavailable${factor.reason != null ? ': ${factor.reason}' : ''}',
              key: const Key('factorUnavailableReason'),
              style: AppTypography.metricSubLabel,
            ),
        ],
      ),
    );
  }
}

class _StatusChip extends StatelessWidget {
  final bool isAvailable;

  const _StatusChip({required this.isAvailable});

  @override
  Widget build(BuildContext context) {
    final color = isAvailable ? AppColors.positive : AppColors.textMuted;
    return Container(
      padding:
          const EdgeInsets.symmetric(horizontal: AppSpacing.sm, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(4),
      ),
      child: Text(
        isAvailable ? 'AVAILABLE' : 'UNAVAILABLE',
        style: TextStyle(
            fontSize: 10,
            fontWeight: FontWeight.w700,
            letterSpacing: 0.4,
            color: color),
      ),
    );
  }
}

class _ExposureBar extends StatelessWidget {
  final double exposure;

  const _ExposureBar({required this.exposure});

  @override
  Widget build(BuildContext context) {
    final clamped = exposure.clamp(-2.0, 2.0);
    final ratio = (clamped + 2.0) / 4.0;
    final color = exposure >= 0 ? AppColors.accentBlue : AppColors.negative;

    return ClipRRect(
      borderRadius: BorderRadius.circular(4),
      child: LinearProgressIndicator(
        value: ratio,
        minHeight: 6,
        backgroundColor: AppColors.surface,
        valueColor: AlwaysStoppedAnimation<Color>(color),
      ),
    );
  }
}
