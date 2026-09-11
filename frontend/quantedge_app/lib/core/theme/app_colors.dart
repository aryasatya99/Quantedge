import 'package:flutter/material.dart';

/// Design tokens: palet warna dark "fintech" QuantEdge, diambil dari
/// referensi visual Figma Make (design-reference/) sebagai sumber
/// kebenaran visual -- BUKAN hasil generate otomatis dari satu seed
/// color (beda dari ColorScheme.fromSeed yang dipakai AppTheme
/// sebelumnya). Semua warna di sini murni token visual, TIDAK ADA
/// data finansial yang di-hardcode di sini.
class AppColors {
  AppColors._();

  // Background layers (dari gelap ke terang)
  static const Color background = Color(0xFF0A0D14);
  static const Color surface = Color(0xFF12151E);
  static const Color surfaceElevated = Color(0xFF171B26);
  static const Color border = Color(0xFF232838);
  static const Color borderStrong = Color(0xFF2E3446);

  // Teks
  static const Color textPrimary = Color(0xFFE7E9EE);
  static const Color textSecondary = Color(0xFF9299AC);
  static const Color textMuted = Color(0xFF5B6072);

  // Aksen semantik
  static const Color accentBlue = Color(0xFF3B82F6);
  static const Color positive = Color(0xFF10B981);
  static const Color negative = Color(0xFFEF4444);
  static const Color warning = Color(0xFFF59E0B);
  static const Color accentPurple = Color(0xFF8B5CF6);

  /// Warna delta (naik/turun) -- dipakai konsisten di seluruh KPI
  /// card/metric row supaya konvensi hijau=positif, merah=negatif SAMA
  /// di semua tempat (bukan di-styling ulang manual per widget).
  static Color deltaColor(double value) => value >= 0 ? positive : negative;
}
