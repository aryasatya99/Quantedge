import 'package:flutter/material.dart';

import '../theme/app_colors.dart';
import '../theme/app_spacing.dart';

/// Left-border colored banner for backend-reported errors/unavailable
/// reasons -- this exact visual pattern already exists privately in
/// Risk Analytics (`RiskErrorBanner`); extracted here as the shared
/// version for Backtesting and future pages, WITHOUT touching Risk
/// Analytics (already approved, left untouched per instruction).
class ErrorBanner extends StatelessWidget {
  final String message;

  const ErrorBanner({super.key, required this.message});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.md, vertical: AppSpacing.sm),
      decoration: BoxDecoration(
        color: AppColors.negative.withValues(alpha: 0.08),
        border:
            const Border(left: BorderSide(color: AppColors.negative, width: 3)),
        borderRadius: BorderRadius.circular(4),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(Icons.error_outline, size: 16, color: AppColors.negative),
          const SizedBox(width: AppSpacing.sm),
          Expanded(
            child: Text(message,
                style:
                    const TextStyle(color: AppColors.negative, fontSize: 12)),
          ),
        ],
      ),
    );
  }
}
