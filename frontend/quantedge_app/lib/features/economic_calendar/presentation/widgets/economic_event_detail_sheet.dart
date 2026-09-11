import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../domain/economic_event.dart';
import 'country_flag.dart';
import 'impact_badge.dart';

/// Bottom sheet detail event: menampilkan seluruh field, dengan "N/A"
/// untuk data yang belum tersedia -- TIDAK PERNAH menampilkan angka
/// palsu untuk field yang null. Restyled ke design system.
class EconomicEventDetailSheet extends StatelessWidget {
  final EconomicEvent event;

  const EconomicEventDetailSheet({super.key, required this.event});

  static Future<void> show(BuildContext context, EconomicEvent event) {
    return showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: AppColors.surface,
      builder: (context) => EconomicEventDetailSheet(event: event),
    );
  }

  String _formatDateTime(DateTime dt) {
    final day = dt.day.toString().padLeft(2, '0');
    final month = dt.month.toString().padLeft(2, '0');
    final hour = dt.hour.toString().padLeft(2, '0');
    final minute = dt.minute.toString().padLeft(2, '0');
    return '${dt.year}-$month-$day  $hour:$minute';
  }

  String _formatValue(double? value, String? unit) {
    if (value == null) return 'N/A';
    final formatted =
        value % 1 == 0 ? value.toStringAsFixed(0) : value.toStringAsFixed(2);
    return unit != null ? '$formatted$unit' : formatted;
  }

  @override
  Widget build(BuildContext context) {
    final flag = countryFlag(event.country);

    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 20, 20, 28),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    flag.isNotEmpty ? '$flag  ${event.event}' : event.event,
                    style: AppTypography.metricValue.copyWith(fontSize: 18),
                  ),
                ),
                ImpactBadge(impact: event.impact),
              ],
            ),
            const SizedBox(height: AppSpacing.lg),
            MetricRow(label: 'Country', value: event.country),
            const Divider(color: AppColors.border, height: 20),
            MetricRow(label: 'Currency', value: event.currency),
            const Divider(color: AppColors.border, height: 20),
            MetricRow(
                label: 'Date & Time', value: _formatDateTime(event.dateTime)),
            const Divider(color: AppColors.border, height: 20),
            MetricRow(label: 'Impact', value: event.impact.label),
            const Divider(color: AppColors.border, height: 20),
            MetricRow(
                label: 'Actual', value: _formatValue(event.actual, event.unit)),
            const Divider(color: AppColors.border, height: 20),
            MetricRow(
                label: 'Forecast',
                value: _formatValue(event.forecast, event.unit)),
            const Divider(color: AppColors.border, height: 20),
            MetricRow(
                label: 'Previous',
                value: _formatValue(event.previous, event.unit)),
            const Divider(color: AppColors.border, height: 20),
            MetricRow(label: 'Source', value: event.source),
          ],
        ),
      ),
    );
  }
}
