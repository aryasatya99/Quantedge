import 'package:flutter/material.dart';

import '../theme/app_colors.dart';
import '../theme/app_spacing.dart';

/// Reusable pill button group untuk filter periode (1M/3M/1Y/All) --
/// murni UI state lokal (visual filter), TIDAK terhubung ke query
/// baru apa pun -- lihat pemanggil untuk apakah filter ini benar-benar
/// mengubah data yang ditampilkan atau baru placeholder visual.
class PeriodFilterPills extends StatelessWidget {
  final List<String> options;
  final String selected;
  final ValueChanged<String> onSelected;

  const PeriodFilterPills({
    super.key,
    required this.options,
    required this.selected,
    required this.onSelected,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: options.map((option) {
        final isSelected = option == selected;
        return Padding(
          padding: const EdgeInsets.only(left: AppSpacing.xs),
          child: InkWell(
            borderRadius: BorderRadius.circular(6),
            onTap: () => onSelected(option),
            child: Container(
              padding: const EdgeInsets.symmetric(
                  horizontal: AppSpacing.sm, vertical: 6),
              decoration: BoxDecoration(
                color:
                    isSelected ? AppColors.surfaceElevated : Colors.transparent,
                border: Border.all(
                    color:
                        isSelected ? AppColors.borderStrong : AppColors.border),
                borderRadius: BorderRadius.circular(6),
              ),
              child: Text(
                option,
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: isSelected
                      ? AppColors.textPrimary
                      : AppColors.textSecondary,
                ),
              ),
            ),
          ),
        );
      }).toList(),
    );
  }
}
