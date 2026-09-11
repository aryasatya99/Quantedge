import 'package:flutter/material.dart';

import '../theme/app_colors.dart';
import '../theme/app_spacing.dart';
import '../theme/app_typography.dart';

/// Reusable baris metrik (label+icon di kiri, angka besar berwarna +
/// sublabel kecil di kanan) -- dipakai "Risk Overview" Dashboard, bisa
/// dipakai ulang di Risk Analytics/Portfolio Theory.
///
/// `value` null berarti metrik TIDAK TERSEDIA dari API existing --
/// ditampilkan "N/A" eksplisit, TIDAK PERNAH dikarang.
class MetricRow extends StatelessWidget {
  final String label;
  final String? value;
  final String? subLabel;
  final Color valueColor;
  final String? tooltip;

  const MetricRow({
    super.key,
    required this.label,
    required this.value,
    this.subLabel,
    this.valueColor = AppColors.textPrimary,
    this.tooltip,
  });

  @override
  Widget build(BuildContext context) {
    final isUnavailable = value == null;

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.sm),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text(label, style: AppTypography.cardLabel),
                    if (tooltip != null) ...[
                      const SizedBox(width: AppSpacing.xs),
                      Tooltip(
                        message: tooltip!,
                        child: const Icon(Icons.info_outline,
                            size: 13, color: AppColors.textMuted),
                      ),
                    ],
                  ],
                ),
                if (subLabel != null) ...[
                  const SizedBox(height: 2),
                  Text(subLabel!, style: AppTypography.metricSubLabel),
                ],
              ],
            ),
          ),
          Text(
            value ?? 'N/A',
            style: AppTypography.metricValue.copyWith(
              color: isUnavailable ? AppColors.textMuted : valueColor,
            ),
          ),
        ],
      ),
    );
  }
}
