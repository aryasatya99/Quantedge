import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/news_article.dart';

/// Bottom sheet detail artikel: headline, sumber, waktu, kategori,
/// simbol terkait, ringkasan/konten, dan link eksternal (kalau ada).
/// Restyled ke design system AppColors/AppSpacing/AppTypography.
/// Tidak pernah menampilkan data yang tidak tersedia sebagai sesuatu
/// selain "tidak ada" -- tidak ada sentiment/relevance yang dikarang.
class NewsDetailSheet extends StatelessWidget {
  final NewsArticle article;

  const NewsDetailSheet({super.key, required this.article});

  static Future<void> show(BuildContext context, NewsArticle article) {
    return showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: AppColors.surface,
      builder: (context) => NewsDetailSheet(article: article),
    );
  }

  String _formatDateTime(DateTime dt) {
    final day = dt.day.toString().padLeft(2, '0');
    final month = dt.month.toString().padLeft(2, '0');
    final hour = dt.hour.toString().padLeft(2, '0');
    final minute = dt.minute.toString().padLeft(2, '0');
    return '${dt.year}-$month-$day  $hour:$minute';
  }

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 20, 20, 28),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
              decoration: BoxDecoration(
                color: AppColors.surfaceElevated,
                borderRadius: BorderRadius.circular(4),
                border: Border.all(color: AppColors.border),
              ),
              child: Text(
                article.category.toUpperCase(),
                style: AppTypography.sectionLabel.copyWith(fontSize: 10),
              ),
            ),
            const SizedBox(height: AppSpacing.md),
            Text(
              article.headline,
              style: AppTypography.metricValue.copyWith(fontSize: 20),
            ),
            const SizedBox(height: AppSpacing.sm),
            Text(
              '${article.source} · ${_formatDateTime(article.publishedAt)}',
              style: AppTypography.metricSubLabel,
            ),
            if (article.symbols.isNotEmpty) ...[
              const SizedBox(height: AppSpacing.md),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: article.symbols
                    .map(
                      (symbol) => Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 8, vertical: 3),
                        decoration: BoxDecoration(
                          color: AppColors.surfaceElevated,
                          borderRadius: BorderRadius.circular(4),
                        ),
                        child: Text(
                          symbol,
                          style:
                              AppTypography.metricValue.copyWith(fontSize: 12),
                        ),
                      ),
                    )
                    .toList(),
              ),
            ],
            const SizedBox(height: AppSpacing.lg),
            Text(
              article.summary,
              style: AppTypography.cardLabel
                  .copyWith(color: AppColors.textPrimary, fontSize: 14),
            ),
            if (article.articleUrl != null) ...[
              const SizedBox(height: AppSpacing.xl),
              const Text('Source Link', style: AppTypography.sectionLabel),
              const SizedBox(height: AppSpacing.xs),
              SelectableText(
                article.articleUrl!,
                style:
                    const TextStyle(color: AppColors.accentBlue, fontSize: 13),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
