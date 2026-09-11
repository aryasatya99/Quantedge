import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/economic_event.dart';
import 'country_flag.dart';
import 'impact_badge.dart';

/// Satu baris event di daftar kalender ekonomi:
/// waktu | flag+mata uang | nama event | impact | forecast/previous.
/// Restyled ke design system AppColors/AppSpacing/AppTypography.
class EconomicEventCard extends StatelessWidget {
  final EconomicEvent event;
  final VoidCallback onTap;

  const EconomicEventCard(
      {super.key, required this.event, required this.onTap});

  String _formatTime(DateTime dt) {
    final hour = dt.hour.toString().padLeft(2, '0');
    final minute = dt.minute.toString().padLeft(2, '0');
    return '$hour:$minute';
  }

  String _formatValue(double? value, String? unit) {
    if (value == null) return 'N/A';
    final formatted =
        value % 1 == 0 ? value.toStringAsFixed(0) : value.toStringAsFixed(2);
    return unit != null ? '$formatted$unit' : formatted;
  }

  @override
  Widget build(BuildContext context) {
    final isHigh = event.impact.label == 'HIGH';
    final flag = countryFlag(event.country);

    return Container(
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(
            color: isHigh
                ? AppColors.negative.withValues(alpha: 0.4)
                : AppColors.border),
        borderRadius: BorderRadius.circular(10),
      ),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(10),
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.md),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SizedBox(
                width: 52,
                child: Text(
                  _formatTime(event.dateTime),
                  style: AppTypography.metricValue.copyWith(fontSize: 13),
                ),
              ),
              const SizedBox(width: AppSpacing.sm),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                decoration: BoxDecoration(
                  color: AppColors.surfaceElevated,
                  borderRadius: BorderRadius.circular(4),
                ),
                child: Text(
                  flag.isNotEmpty ? '$flag ${event.currency}' : event.currency,
                  style: AppTypography.metricValue.copyWith(fontSize: 11),
                ),
              ),
              const SizedBox(width: AppSpacing.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            event.event,
                            style: AppTypography.cardLabel.copyWith(
                              color: AppColors.textPrimary,
                              fontWeight:
                                  isHigh ? FontWeight.w700 : FontWeight.w500,
                            ),
                          ),
                        ),
                        const SizedBox(width: AppSpacing.sm),
                        ImpactBadge(impact: event.impact),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Forecast ${_formatValue(event.forecast, event.unit)}  ·  '
                      'Previous ${_formatValue(event.previous, event.unit)}',
                      style: AppTypography.metricSubLabel,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
