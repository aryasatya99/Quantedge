import 'package:flutter/material.dart';

import '../theme/app_colors.dart';

/// Shared decoration for an inline (non-modal) search `TextField` --
/// the exact border/fill/hint-style structure that was independently
/// duplicated, byte-for-byte, in News and Markets. Purely
/// presentational (no feature/business logic) -- takes only the parts
/// that genuinely vary (hint text, optional trailing widget).
///
/// NOT used by `SearchSymbolDialog`'s search field: that one is a
/// modal dialog input with intentionally different sizing (no
/// `isDense`, no `focusedBorder`, larger default icon/hint text) and
/// was left as-is rather than forced into this helper.
InputDecoration searchFieldDecoration(
    {required String hintText, Widget? suffixIcon}) {
  return InputDecoration(
    hintText: hintText,
    hintStyle: const TextStyle(color: AppColors.textMuted, fontSize: 13),
    prefixIcon:
        const Icon(Icons.search, color: AppColors.textSecondary, size: 18),
    isDense: true,
    filled: true,
    fillColor: AppColors.surface,
    border: OutlineInputBorder(
      borderRadius: BorderRadius.circular(8),
      borderSide: const BorderSide(color: AppColors.border),
    ),
    enabledBorder: OutlineInputBorder(
      borderRadius: BorderRadius.circular(8),
      borderSide: const BorderSide(color: AppColors.border),
    ),
    focusedBorder: OutlineInputBorder(
      borderRadius: BorderRadius.circular(8),
      borderSide: const BorderSide(color: AppColors.accentBlue),
    ),
    suffixIcon: suffixIcon,
  );
}
