import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/section_card.dart';
import '../../domain/news_article.dart' hide NewsPage;
import '../../domain/news_article.dart' as news_domain show NewsPage;
import '../providers/news_provider.dart';
import '../providers/news_state.dart';
import '../widgets/news_card.dart';
import '../widgets/news_detail_sheet.dart';
import '../widgets/news_filter.dart';

const _defaultPageSize = 20;

/// News -- restyled to match the established dark "fintech" design
/// system (SWFTLT visual reference), while `newsNotifierProvider`
/// (GET /news) is UNCHANGED. Trending Symbols/Top Sources are computed
/// client-side from the real fetched article page (not a backend
/// field). SWFTLT's sentiment (bullish/bearish/neutral) and relevance
/// (high/medium/low) badges are deliberately OMITTED -- `NewsArticle`
/// has no such fields and QuantEdge does not classify news, so no
/// fabricated classification is shown anywhere on this page.
class NewsPage extends ConsumerStatefulWidget {
  const NewsPage({super.key});

  @override
  ConsumerState<NewsPage> createState() => _NewsPageState();
}

class _NewsPageState extends ConsumerState<NewsPage> {
  final _searchController = TextEditingController();
  String? _category;
  String? _source;
  String? _symbol;
  String? _search;
  int _page = 1;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _fetch());
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  void _fetch() {
    ref.read(newsNotifierProvider.notifier).loadNews(
          symbol: _symbol,
          category: _category,
          source: _source,
          search: _search,
          page: _page,
          pageSize: _defaultPageSize,
        );
  }

  void _onSearchSubmitted(String value) {
    setState(() {
      _search = value.isEmpty ? null : value;
      _page = 1;
    });
    _fetch();
  }

  void _onCategoryChanged(String? value) {
    setState(() {
      _category = value;
      _page = 1;
    });
    _fetch();
  }

  void _onSourceChanged(String? value) {
    setState(() {
      _source = value;
      _page = 1;
    });
    _fetch();
  }

  void _onSymbolChanged(String? value) {
    setState(() {
      _symbol = value;
      _page = 1;
    });
    _fetch();
  }

  void _onRefresh() {
    _page = 1;
    ref.read(newsNotifierProvider.notifier).refresh();
  }

  void _goToPage(int page) {
    setState(() => _page = page);
    _fetch();
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(newsNotifierProvider);

    return ColoredBox(
      color: AppColors.background,
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.lg,
              AppSpacing.lg,
              AppSpacing.lg,
              AppSpacing.sm,
            ),
            child: Text(
              'Latest market news and headlines from real fetched articles.',
              style: AppTypography.metricSubLabel,
            ),
          ),
          NewsSearchBar(
            controller: _searchController,
            onSubmitted: _onSearchSubmitted,
            onRefresh: _onRefresh,
          ),
          NewsFilterBar(
            category: _category,
            source: _source,
            symbol: _symbol,
            onCategoryChanged: _onCategoryChanged,
            onSourceChanged: _onSourceChanged,
            onSymbolChanged: _onSymbolChanged,
          ),
          const SizedBox(height: AppSpacing.sm),
          const Divider(color: AppColors.border, height: 1),
          Expanded(child: _buildBody(context, state)),
        ],
      ),
    );
  }

  Widget _buildBody(BuildContext context, NewsState state) {
    return switch (state) {
      NewsInitial() ||
      NewsLoading() =>
        const Center(child: CircularProgressIndicator()),
      NewsSuccess(:final page) => _buildSuccess(page),
      NewsEmpty() => const Center(
          child: Padding(
            padding: EdgeInsets.all(AppSpacing.xxl),
            child: Text(
              'No news articles found for the selected filters.',
              style: AppTypography.metricSubLabel,
              textAlign: TextAlign.center,
            ),
          ),
        ),
      NewsError(:final message) => Center(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.xxl),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.error_outline,
                    size: 40, color: AppColors.negative),
                const SizedBox(height: AppSpacing.md),
                const Text(
                  'Unable to load news.',
                  style: TextStyle(
                      color: AppColors.textPrimary,
                      fontWeight: FontWeight.w600),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: AppSpacing.xs),
                Text(message,
                    style: AppTypography.metricSubLabel,
                    textAlign: TextAlign.center),
                const SizedBox(height: AppSpacing.lg),
                FilledButton(onPressed: _fetch, child: const Text('Retry')),
              ],
            ),
          ),
        ),
    };
  }

  Widget _buildSuccess(news_domain.NewsPage page) {
    final isWide = MediaQuery.of(context).size.width >= 900;

    final list = Column(
      children: [
        Expanded(
          child: ListView.separated(
            key: const Key('newsListView'),
            padding: const EdgeInsets.all(AppSpacing.lg),
            itemCount: page.articles.length,
            separatorBuilder: (_, __) => const SizedBox(height: AppSpacing.md),
            itemBuilder: (context, index) {
              final article = page.articles[index];
              return NewsCard(
                  article: article,
                  onTap: () => NewsDetailSheet.show(context, article));
            },
          ),
        ),
        if (page.totalPages > 1)
          _PaginationFooter(page: page, onPageSelected: _goToPage),
      ],
    );

    if (!isWide) return list;

    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Expanded(flex: 3, child: list),
        SizedBox(
          width: 260,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(
                0, AppSpacing.lg, AppSpacing.lg, AppSpacing.lg),
            child: Column(
              children: [
                SectionCard(
                  title: 'Trending Symbols',
                  child: _TrendingSymbols(articles: page.articles),
                ),
                const SizedBox(height: AppSpacing.lg),
                SectionCard(
                  title: 'Top Sources',
                  child: _TopSources(articles: page.articles),
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

/// Frekuensi simbol dihitung dari artikel yang benar-benar sudah
/// diambil di halaman saat ini (bukan agregasi backend) -- jadi hanya
/// merefleksikan apa yang sedang ditampilkan, bukan tren pasar
/// keseluruhan.
class _TrendingSymbols extends StatelessWidget {
  final List<NewsArticle> articles;

  const _TrendingSymbols({required this.articles});

  @override
  Widget build(BuildContext context) {
    final counts = <String, int>{};
    for (final article in articles) {
      for (final symbol in article.symbols) {
        counts[symbol] = (counts[symbol] ?? 0) + 1;
      }
    }

    if (counts.isEmpty) {
      return const Text('No symbols in current results.',
          style: AppTypography.metricSubLabel);
    }

    final sorted = counts.entries.toList()
      ..sort((a, b) => b.value.compareTo(a.value));

    return Wrap(
      spacing: AppSpacing.sm,
      runSpacing: AppSpacing.sm,
      children: sorted.take(10).map((entry) {
        return Container(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
          decoration: BoxDecoration(
            color: AppColors.surfaceElevated,
            borderRadius: BorderRadius.circular(4),
            border: Border.all(color: AppColors.border),
          ),
          child: Text(
            '${entry.key} · ${entry.value}',
            style: AppTypography.metricValue.copyWith(fontSize: 12),
          ),
        );
      }).toList(),
    );
  }
}

class _TopSources extends StatelessWidget {
  final List<NewsArticle> articles;

  const _TopSources({required this.articles});

  @override
  Widget build(BuildContext context) {
    final counts = <String, int>{};
    for (final article in articles) {
      counts[article.source] = (counts[article.source] ?? 0) + 1;
    }

    if (counts.isEmpty) {
      return const Text('No sources in current results.',
          style: AppTypography.metricSubLabel);
    }

    final sorted = counts.entries.toList()
      ..sort((a, b) => b.value.compareTo(a.value));

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (var i = 0; i < sorted.length; i++) ...[
          if (i > 0) const Divider(color: AppColors.border, height: 16),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(sorted[i].key, style: AppTypography.cardLabel),
              Text('${sorted[i].value}',
                  style: AppTypography.metricValue.copyWith(fontSize: 13)),
            ],
          ),
        ],
      ],
    );
  }
}

class _PaginationFooter extends StatelessWidget {
  final news_domain.NewsPage page;
  final ValueChanged<int> onPageSelected;

  const _PaginationFooter({required this.page, required this.onPageSelected});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.sm),
      decoration: const BoxDecoration(
        border: Border(top: BorderSide(color: AppColors.border)),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          IconButton(
            tooltip: 'Previous page',
            onPressed:
                page.page > 1 ? () => onPageSelected(page.page - 1) : null,
            icon:
                const Icon(Icons.chevron_left, color: AppColors.textSecondary),
          ),
          Text(
            'Page ${page.page} of ${page.totalPages}',
            style: AppTypography.metricSubLabel,
          ),
          IconButton(
            tooltip: 'Next page',
            onPressed: page.page < page.totalPages
                ? () => onPageSelected(page.page + 1)
                : null,
            icon:
                const Icon(Icons.chevron_right, color: AppColors.textSecondary),
          ),
        ],
      ),
    );
  }
}
