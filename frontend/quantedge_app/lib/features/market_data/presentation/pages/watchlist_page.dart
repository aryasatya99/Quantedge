import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/search_field_decoration.dart';
import '../../../../core/widgets/section_card.dart';
import '../../domain/quote.dart';
import '../../domain/watchlist_item.dart';
import '../providers/market_data_provider.dart';
import '../widgets/search_symbol_dialog.dart';
import '../widgets/watchlist_row.dart';

/// Watchlist -- restyled to match the Dashboard/Portfolio redesign's
/// dark "fintech" design system (design-reference/). `watchlistProvider`
/// (add/remove symbols) REMAINS the source of truth for the page's own
/// loading/empty/error state and every action -- unchanged from before
/// the redesign. Per-row price/change data comes from the market_data
/// feature's EXISTING providers (`quoteProvider`, `liveTradeStreamProvider`
/// -- see WatchlistRow), no new endpoints.
///
/// Search and sort (added to match SWFTLT `Watchlist.tsx`) are BOTH
/// purely client-side over the already-loaded real `items`/quotes --
/// no new provider, repository, or network call. Fields SWFTLT shows
/// that QuantEdge's backend does not provide (market open/closed,
/// volume, sparkline, sector) are deliberately NOT added here.
class WatchlistPage extends ConsumerWidget {
  const WatchlistPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final watchlistAsync = ref.watch(watchlistProvider);

    return ColoredBox(
      color: AppColors.background,
      child: watchlistAsync.when(
        data: (items) => items.isEmpty
            ? const _EmptyWatchlistState()
            : _WatchlistBody(items: items),
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (error, stack) => _ErrorState(
          message: '$error',
          onRetry: () => ref.invalidate(watchlistProvider),
        ),
      ),
    );
  }
}

enum _SortKey { symbol, price, change }

class _WatchlistBody extends ConsumerStatefulWidget {
  final List<WatchlistItem> items;

  const _WatchlistBody({required this.items});

  @override
  ConsumerState<_WatchlistBody> createState() => _WatchlistBodyState();
}

class _WatchlistBodyState extends ConsumerState<_WatchlistBody> {
  final _searchController = TextEditingController();
  String _query = '';
  _SortKey _sortKey = _SortKey.symbol;
  bool _sortAscending = true;

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _removeItem(WatchlistItem item) async {
    try {
      await ref.read(watchlistProvider.notifier).removeItem(item.id);
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Failed to remove ${item.symbol}: $e')),
        );
      }
    }
  }

  void _openAddSymbolDialog(BuildContext context) {
    showDialog(
        context: context, builder: (context) => const SearchSymbolDialog());
  }

  void _setSortKey(_SortKey key) {
    setState(() {
      if (_sortKey == key) {
        _sortAscending = !_sortAscending;
      } else {
        _sortKey = key;
        _sortAscending = true;
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final query = _query.trim().toLowerCase();
    final filtered = query.isEmpty
        ? widget.items
        : widget.items
            .where((item) => item.symbol.toLowerCase().contains(query))
            .toList();

    // Read (not create) the SAME `quoteProvider` cache entries each
    // `WatchlistRow` already watches -- this does not trigger any
    // extra network request, it only lets the sort comparator see the
    // already-in-flight/resolved real quote for Price/Change ordering.
    // Missing/loading/error quotes resolve to `null` and are NEVER
    // treated as 0 -- they sort after every symbol with a real value.
    final quotesBySymbol = <String, Quote?>{
      for (final item in filtered)
        item.symbol: ref.watch(quoteProvider(item.symbol)).valueOrNull,
    };

    final sorted = [...filtered]..sort((a, b) {
        if (_sortKey == _SortKey.symbol) {
          final result = a.symbol.compareTo(b.symbol);
          return _sortAscending ? result : -result;
        }
        final valueA = _sortKey == _SortKey.price
            ? quotesBySymbol[a.symbol]?.currentPrice
            : quotesBySymbol[a.symbol]?.change;
        final valueB = _sortKey == _SortKey.price
            ? quotesBySymbol[b.symbol]?.currentPrice
            : quotesBySymbol[b.symbol]?.change;
        // Missing quotes always sort last, independent of direction --
        // only real-value comparisons flip with ascending/descending.
        return _compareNullableDouble(valueA, valueB,
            ascending: _sortAscending);
      });

    return SingleChildScrollView(
      key: const Key('watchlistScrollView'),
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              const Expanded(
                child: Text(
                  'Track real-time quotes for the symbols you follow.',
                  style: AppTypography.metricSubLabel,
                ),
              ),
              const SizedBox(width: AppSpacing.lg),
              FilledButton.icon(
                key: const Key('watchlistAddSymbolButton'),
                onPressed: () => _openAddSymbolDialog(context),
                icon: const Icon(Icons.add, size: 18),
                label: const Text('Add Symbol'),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.lg),
          SizedBox(
            width: 280,
            child: TextField(
              key: const Key('watchlistSearchField'),
              controller: _searchController,
              style:
                  const TextStyle(color: AppColors.textPrimary, fontSize: 13),
              decoration:
                  searchFieldDecoration(hintText: 'Search watchlist...'),
              onChanged: (value) => setState(() => _query = value),
            ),
          ),
          const SizedBox(height: AppSpacing.md),
          Row(
            children: [
              const Text('Sort:', style: AppTypography.metricSubLabel),
              const SizedBox(width: AppSpacing.sm),
              _SortChip(
                key: const Key('watchlistSortSymbol'),
                label: 'Symbol',
                isActive: _sortKey == _SortKey.symbol,
                ascending: _sortAscending,
                onTap: () => _setSortKey(_SortKey.symbol),
              ),
              const SizedBox(width: AppSpacing.xs),
              _SortChip(
                key: const Key('watchlistSortPrice'),
                label: 'Price',
                isActive: _sortKey == _SortKey.price,
                ascending: _sortAscending,
                onTap: () => _setSortKey(_SortKey.price),
              ),
              const SizedBox(width: AppSpacing.xs),
              _SortChip(
                key: const Key('watchlistSortChange'),
                label: 'Change',
                isActive: _sortKey == _SortKey.change,
                ascending: _sortAscending,
                onTap: () => _setSortKey(_SortKey.change),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.xl),
          SectionCard(
            title: 'WATCHLIST',
            trailing: Text(
              '${sorted.length} symbol${sorted.length == 1 ? '' : 's'}',
              style: AppTypography.metricSubLabel,
            ),
            child: sorted.isEmpty
                ? const _NoSearchResultsState()
                : Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      for (var i = 0; i < sorted.length; i++) ...[
                        if (i > 0)
                          const Divider(color: AppColors.border, height: 1),
                        WatchlistRow(
                          key: ValueKey('watchlistRow_${sorted[i].id}'),
                          symbol: sorted[i].symbol,
                          itemId: sorted[i].id,
                          onDelete: () => _removeItem(sorted[i]),
                        ),
                      ],
                    ],
                  ),
          ),
        ],
      ),
    );
  }
}

/// Nulls (quote not loaded/available) always sort after every symbol
/// with a real value, regardless of `ascending` -- a missing quote is
/// never treated as if it were 0. Only the ordering between two real
/// values flips with `ascending`.
int _compareNullableDouble(double? a, double? b, {required bool ascending}) {
  if (a == null && b == null) return 0;
  if (a == null) return 1;
  if (b == null) return -1;
  final result = a.compareTo(b);
  return ascending ? result : -result;
}

class _SortChip extends StatelessWidget {
  final String label;
  final bool isActive;
  final bool ascending;
  final VoidCallback onTap;

  const _SortChip({
    super.key,
    required this.label,
    required this.isActive,
    required this.ascending,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      borderRadius: BorderRadius.circular(6),
      onTap: onTap,
      child: Container(
        padding:
            const EdgeInsets.symmetric(horizontal: AppSpacing.sm, vertical: 6),
        decoration: BoxDecoration(
          color: isActive ? AppColors.surfaceElevated : Colors.transparent,
          border: Border.all(
              color: isActive ? AppColors.borderStrong : AppColors.border),
          borderRadius: BorderRadius.circular(6),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              label,
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color:
                    isActive ? AppColors.textPrimary : AppColors.textSecondary,
              ),
            ),
            if (isActive) ...[
              const SizedBox(width: 4),
              Icon(
                ascending ? Icons.arrow_upward : Icons.arrow_downward,
                size: 12,
                color: AppColors.textPrimary,
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _NoSearchResultsState extends StatelessWidget {
  const _NoSearchResultsState();

  @override
  Widget build(BuildContext context) {
    return const Padding(
      padding: EdgeInsets.symmetric(vertical: AppSpacing.lg),
      child: Text(
        'No symbols in your watchlist match your search.',
        style: AppTypography.metricSubLabel,
      ),
    );
  }
}

class _EmptyWatchlistState extends StatelessWidget {
  const _EmptyWatchlistState();

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.xxl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.visibility_outlined,
                size: 48, color: AppColors.textMuted),
            const SizedBox(height: AppSpacing.md),
            const Text(
              'Your watchlist is empty',
              style: TextStyle(
                  color: AppColors.textPrimary,
                  fontSize: 16,
                  fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: AppSpacing.sm),
            const Text(
              'Add a symbol to start tracking its price in real time.',
              style: AppTypography.metricSubLabel,
            ),
            const SizedBox(height: AppSpacing.lg),
            Builder(
              builder: (context) => FilledButton.icon(
                key: const Key('watchlistEmptyAddSymbolButton'),
                onPressed: () => showDialog(
                  context: context,
                  builder: (context) => const SearchSymbolDialog(),
                ),
                icon: const Icon(Icons.add, size: 18),
                label: const Text('Add Symbol'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _ErrorState extends StatelessWidget {
  final String message;
  final VoidCallback onRetry;

  const _ErrorState({required this.message, required this.onRetry});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.xxl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.error_outline,
                size: 40, color: AppColors.negative),
            const SizedBox(height: AppSpacing.md),
            const Text(
              'Unable to load watchlist.',
              style: TextStyle(
                  color: AppColors.textPrimary, fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: AppSpacing.xs),
            Text(message,
                style: AppTypography.metricSubLabel,
                textAlign: TextAlign.center),
            const SizedBox(height: AppSpacing.lg),
            FilledButton(
              key: const Key('watchlistRetryButton'),
              onPressed: onRetry,
              child: const Text('Retry'),
            ),
          ],
        ),
      ),
    );
  }
}
