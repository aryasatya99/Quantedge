import 'package:flutter/material.dart';

import 'app_colors.dart';

/// Design tokens: typography, dipakai untuk elemen dashboard/shell
/// yang butuh gaya konsisten dengan referensi visual Figma Make --
/// angka finansial (harga, %, ratio) pakai font monospace (lebar
/// karakter seragam, pola umum platform trading) supaya kolom angka
/// rapi sejajar, TANPA menambah dependency baru (pakai fallback
/// 'monospace' generik bawaan platform, bukan paket font seperti
/// google_fonts).
class AppTypography {
  AppTypography._();

  static const String _monoFallback = 'monospace';

  /// Label section huruf kapital kecil (mis. "PORTFOLIO OVERVIEW").
  static const TextStyle sectionLabel = TextStyle(
    fontSize: 12,
    fontWeight: FontWeight.w600,
    letterSpacing: 1.1,
    color: AppColors.textSecondary,
  );

  /// Label kecil di dalam card (mis. "Portfolio Value").
  static const TextStyle cardLabel = TextStyle(
    fontSize: 13,
    fontWeight: FontWeight.w500,
    color: AppColors.textSecondary,
  );

  /// Angka besar utama KPI card (mis. "$95,840.22").
  static const TextStyle kpiValue = TextStyle(
    fontSize: 26,
    fontWeight: FontWeight.w700,
    color: AppColors.textPrimary,
    fontFamily: _monoFallback,
    height: 1.15,
  );

  /// Sublabel delta kecil di bawah angka utama (mis. "+2.14% Today").
  static const TextStyle kpiDelta = TextStyle(
    fontSize: 12,
    fontWeight: FontWeight.w600,
    fontFamily: _monoFallback,
  );

  /// Angka metrik ukuran sedang (Risk Overview, dsb).
  static const TextStyle metricValue = TextStyle(
    fontSize: 16,
    fontWeight: FontWeight.w700,
    fontFamily: _monoFallback,
    color: AppColors.textPrimary,
  );

  static const TextStyle metricSubLabel = TextStyle(
    fontSize: 11,
    color: AppColors.textMuted,
  );

  static const TextStyle navLabel = TextStyle(
    fontSize: 13,
    fontWeight: FontWeight.w500,
  );

  static const TextStyle navSectionLabel = TextStyle(
    fontSize: 11,
    fontWeight: FontWeight.w600,
    letterSpacing: 1.0,
    color: AppColors.textMuted,
  );
}
