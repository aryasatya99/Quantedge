import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../domain/event_impact.dart';

/// Badge visual untuk tingkat dampak event -- HIGH harus mudah dibedakan
/// sekilas dari MEDIUM/LOW (warna solid vs outline), memakai AppColors
/// semantic tokens (negative/warning/textSecondary) alih-alih warna
/// Material generik.
class ImpactBadge extends StatelessWidget {
  final EventImpact impact;

  const ImpactBadge({super.key, required this.impact});

  Color get _color {
    switch (impact) {
      case EventImpact.high:
        return AppColors.negative;
      case EventImpact.medium:
        return AppColors.warning;
      case EventImpact.low:
        return AppColors.textSecondary;
    }
  }

  @override
  Widget build(BuildContext context) {
    final color = _color;
    final isHigh = impact == EventImpact.high;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: isHigh ? color : color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(4),
        border: isHigh ? null : Border.all(color: color, width: 1),
      ),
      child: Text(
        impact.label,
        style: TextStyle(
          color: isHigh ? AppColors.textPrimary : color,
          fontSize: 11,
          fontWeight: FontWeight.bold,
          letterSpacing: 0.5,
        ),
      ),
    );
  }
}
