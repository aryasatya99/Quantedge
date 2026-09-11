import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/news_article.dart';

/// Satu kartu berita: [Category] di atas, headline, sumber & waktu,
/// ringkasan singkat, dan simbol terkait (kalau ada) -- restyled ke
/// design system AppColors/AppSpacing/AppTypography (SWFTLT visual
/// reference). Tidak ada badge sentiment/relevance -- `NewsArticle`
/// tidak punya field tersebut, jadi tidak ditampilkan sama sekali.
class NewsCard extends StatelessWidget {
  final NewsArticle article;
  final VoidCallback onTap;

  const NewsCard({super.key, required this.article, required this.onTap});

  String _relativeTime(DateTime dt) {
    final diff = DateTime.now().difference(dt);
    if (diff.inMinutes < 1) return 'Just now';
    if (diff.inMinutes < 60) return '${diff.inMinutes}m ago';
    if (diff.inHours < 24) return '${diff.inHours}h ago';
    return '${diff.inDays}d ago';
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(color: AppColors.border),
        borderRadius: BorderRadius.circular(10),
      ),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(10),
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: Column(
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
              const SizedBox(height: AppSpacing.sm),
              Text(
                article.headline,
                style: AppTypography.metricValue.copyWith(fontSize: 15),
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
              ),
              const SizedBox(height: 4),
              Text(
                '${article.source} · ${_relativeTime(article.publishedAt)}',
                style: AppTypography.metricSubLabel,
              ),
              const SizedBox(height: AppSpacing.sm),
              Text(
                article.summary,
                style: AppTypography.cardLabel,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
              ),
              if (article.symbols.isNotEmpty) ...[
                const SizedBox(height: AppSpacing.sm),
                Wrap(
                  spacing: 6,
                  runSpacing: 4,
                  children: article.symbols
                      .map(
                        (symbol) => Container(
                          padding: const EdgeInsets.symmetric(
                              horizontal: 6, vertical: 2),
                          decoration: BoxDecoration(
                            color: AppColors.surfaceElevated,
                            borderRadius: BorderRadius.circular(4),
                          ),
                          child: Text(
                            symbol,
                            style: AppTypography.metricValue
                                .copyWith(fontSize: 11),
                          ),
                        ),
                      )
                      .toList(),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
