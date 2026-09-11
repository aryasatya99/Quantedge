import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';

/// Shared input decoration for Strategy Builder's rule-editing form
/// controls (Phase A visual polish) -- SAME token values/border
/// pattern already used by Settings/News/Markets, extracted here only
/// because this one feature's editors (ConditionRow/OperandEditor/
/// PositionSizingEditor) repeat it many times over. Not a parallel
/// design system -- purely `AppColors` values, no new tokens.
InputDecoration strategyFieldDecoration({String? label, String? hint}) {
  return InputDecoration(
    labelText: label,
    hintText: hint,
    labelStyle: const TextStyle(color: AppColors.textSecondary, fontSize: 12),
    hintStyle: const TextStyle(color: AppColors.textMuted, fontSize: 12),
    isDense: true,
    contentPadding: const EdgeInsets.symmetric(horizontal: 10, vertical: 10),
    filled: true,
    fillColor: AppColors.surfaceElevated,
    border: OutlineInputBorder(
      borderRadius: BorderRadius.circular(6),
      borderSide: const BorderSide(color: AppColors.border),
    ),
    enabledBorder: OutlineInputBorder(
      borderRadius: BorderRadius.circular(6),
      borderSide: const BorderSide(color: AppColors.border),
    ),
    focusedBorder: OutlineInputBorder(
      borderRadius: BorderRadius.circular(6),
      borderSide: const BorderSide(color: AppColors.accentBlue),
    ),
  );
}
