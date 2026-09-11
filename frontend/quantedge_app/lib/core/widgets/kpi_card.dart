import 'package:flutter/material.dart';

import '../theme/app_colors.dart';
import '../theme/app_spacing.dart';
import '../theme/app_typography.dart';

/// Reusable KPI card (label + info icon, angka besar, sublabel delta
/// berwarna, garis aksen di atas) -- dipakai Dashboard, bisa dipakai
/// ulang halaman lain yang butuh pola sama (Portfolio, Risk Analytics,
/// dst).
///
/// `value`/`delta` null berarti metrik TIDAK TERSEDIA dari API existing
/// -- card menampilkan "N/A" secara eksplisit (TIDAK PERNAH
/// menampilkan angka 0/kosong yang bisa disalahartikan sebagai data
/// asli), konsisten dengan konvensi nullable->N/A yang sudah dipakai
/// ReportRiskSection dkk.
class KpiCard extends StatelessWidget {
  final String label;
  final String? value;
  final String? deltaLabel;
  final double? deltaValue;
  final String? subLabel;
  final Color accentColor;
  final String? tooltip;

  const KpiCard({
    super.key,
    required this.label,
    required this.value,
    this.deltaLabel,
    this.deltaValue,
    this.subLabel,
    this.accentColor = AppColors.accentBlue,
    this.tooltip,
  });

  @override
  Widget build(BuildContext context) {
    final isUnavailable = value == null;

    return Container(
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(color: AppColors.border),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
              height: 2,
              color: accentColor.withValues(alpha: isUnavailable ? 0.25 : 1)),
          Padding(
            padding: const EdgeInsets.all(AppSpacing.lg),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Flexible(
                      child: Text(label,
                          style: AppTypography.cardLabel,
                          overflow: TextOverflow.ellipsis),
                    ),
                    if (tooltip != null) ...[
                      const SizedBox(width: AppSpacing.xs),
                      Tooltip(
                        message: tooltip!,
                        child: const Icon(Icons.info_outline,
                            size: 14, color: AppColors.textMuted),
                      ),
                    ],
                  ],
                ),
                const SizedBox(height: AppSpacing.sm),
                Text(
                  value ?? 'N/A',
                  style: isUnavailable
                      ? AppTypography.kpiValue
                          .copyWith(color: AppColors.textMuted, fontSize: 20)
                      : AppTypography.kpiValue,
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: AppSpacing.xs),
                if (deltaLabel != null && deltaValue != null)
                  Text(
                    deltaLabel!,
                    style: AppTypography.kpiDelta
                        .copyWith(color: AppColors.deltaColor(deltaValue!)),
                  )
                else if (subLabel != null)
                  Text(subLabel!, style: AppTypography.metricSubLabel),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
