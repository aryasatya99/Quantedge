import 'package:flutter/material.dart';

import 'app_colors.dart';

/// Kelas AppTheme mendefinisikan tema visual aplikasi QuantEdge.
///
/// Menggunakan Material 3 (useMaterial3: true).
///
/// `darkTheme` (default aplikasi sejak redesign Figma Make -- lihat
/// main.dart) TIDAK LAGI di-generate murni dari satu seed color, tapi
/// dari token AppColors eksplisit (design-reference/ sebagai sumber
/// kebenaran visual) supaya background/surface/border/teks match
/// palet dark "fintech" di referensi -- `primary` tetap dipakai
/// Material widget bawaan (Switch, Checkbox, dst di halaman lain yang
/// belum di-restyle) supaya seluruh app tetap konsisten satu warna
/// aksen, BUKAN pecah jadi dua sistem warna berbeda.
///
/// `lightTheme` DIPERTAHANKAN APA ADANYA (seed color lama) -- tidak
/// dipakai default lagi, tapi tidak dihapus supaya tidak breaking
/// kalau ada kode lain yang mengacu ke sana.
class AppTheme {
  AppTheme._();

  static const Color _seedColor = Color(0xFF1A56DB);

  static ThemeData get lightTheme {
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.light,
      colorScheme: ColorScheme.fromSeed(
        seedColor: _seedColor,
        brightness: Brightness.light,
      ),
      fontFamily: 'Roboto',
    );
  }

  static ThemeData get darkTheme {
    final colorScheme = ColorScheme.fromSeed(
      seedColor: AppColors.accentBlue,
      brightness: Brightness.dark,
    ).copyWith(
      surface: AppColors.surface,
      onSurface: AppColors.textPrimary,
      surfaceContainerHighest: AppColors.surfaceElevated,
      onSurfaceVariant: AppColors.textSecondary,
      outline: AppColors.border,
      outlineVariant: AppColors.border,
      primary: AppColors.accentBlue,
      error: AppColors.negative,
    );

    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      colorScheme: colorScheme,
      scaffoldBackgroundColor: AppColors.background,
      fontFamily: 'Roboto',
      cardTheme: CardThemeData(
        color: AppColors.surface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(10),
          side: const BorderSide(color: AppColors.border),
        ),
      ),
      dividerColor: AppColors.border,
      appBarTheme: const AppBarTheme(
        backgroundColor: AppColors.background,
        foregroundColor: AppColors.textPrimary,
        elevation: 0,
      ),
    );
  }
}
