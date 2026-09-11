import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/search_field_decoration.dart';
import '../../../market_data/domain/symbol_search_result.dart';
import '../../../market_data/presentation/providers/market_data_provider.dart';
import '../widgets/market_symbol_detail.dart';

/// Markets -- REAL symbol discovery/quote experience berdasarkan
/// backend audit yang sudah disetujui. TIDAK mem-preload symbol apa
/// pun (bukan screener/full-market table) -- hanya menampilkan data
/// symbol yang benar-benar dicari/dipilih user, memakai
/// `searchSymbol()`/`quoteProvider`/`liveTradeStreamProvider`/
/// `historicalPricesProvider` yang SUDAH ADA (tidak ada API client
/// atau state management baru).
class MarketsPage extends ConsumerStatefulWidget {
  const MarketsPage({super.key});

  @override
  ConsumerState<MarketsPage> createState() => _MarketsPageState();
}

enum _SortBy { symbolAsc, symbolDesc }

class _MarketsPageState extends ConsumerState<MarketsPage> {
  final _searchController = TextEditingController();
  Timer? _debounce;
  List<SymbolSearchResult> _results = [];
  bool _isSearching = false;
  String? _error;
  String? _selectedSymbol;
  SymbolSearchResult? _selectedMeta;
  _SortBy _sortBy = _SortBy.symbolAsc;

  @override
  void dispose() {
    _searchController.dispose();
    _debounce?.cancel();
    super.dispose();
  }

  void _onSearchChanged(String query) {
    _debounce?.cancel();
    if (query.trim().isEmpty) {
      setState(() {
        _results = [];
        _error = null;
      });
      return;
    }
    _debounce = Timer(const Duration(milliseconds: 400), () => _search(query));
  }

  Future<void> _search(String query) async {
    setState(() {
      _isSearching = true;
      _error = null;
    });
    try {
      final repository = ref.read(marketDataRepositoryProvider);
      final results = await repository.searchSymbol(query);
      if (!mounted) return;
      setState(() => _results = results);
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = 'Search failed: $e';
        _results = [];
      });
    } finally {
      if (mounted) setState(() => _isSearching = false);
    }
  }

  void _selectSymbol(SymbolSearchResult result) {
    setState(() {
      _selectedSymbol = result.symbol;
      _selectedMeta = result;
    });
  }

  List<SymbolSearchResult> get _sortedResults {
    final sorted = List<SymbolSearchResult>.from(_results);
    sorted.sort((a, b) => _sortBy == _SortBy.symbolAsc
        ? a.symbol.compareTo(b.symbol)
        : b.symbol.compareTo(a.symbol));
    return sorted;
  }

  @override
  Widget build(BuildContext context) {
    return ColoredBox(
      color: AppColors.background,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(
                AppSpacing.lg, AppSpacing.lg, AppSpacing.lg, AppSpacing.sm),
            child: Text(
              'Search a real symbol to view its quote, price history, and calculated 52-week range. '
              'Results reflect only what the market-data provider returns -- not a full market universe.',
              style: AppTypography.metricSubLabel,
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
            child: TextField(
              key: const Key('marketsSearchField'),
              controller: _searchController,
              style:
                  const TextStyle(color: AppColors.textPrimary, fontSize: 13),
              decoration: searchFieldDecoration(
                hintText: 'e.g. AAPL, Tesla, BINANCE:BTCUSDT',
                suffixIcon: _isSearching
                    ? const Padding(
                        padding: EdgeInsets.all(12.0),
                        child: SizedBox(
                          height: 14,
                          width: 14,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        ),
                      )
                    : null,
              ),
              onChanged: _onSearchChanged,
            ),
          ),
          const SizedBox(height: AppSpacing.sm),
          const Divider(color: AppColors.border, height: 1),
          Expanded(child: _buildBody(context)),
        ],
      ),
    );
  }

  Widget _buildBody(BuildContext context) {
    final isWide = MediaQuery.of(context).size.width >= 900;

    final resultsPane = _buildResultsPane();
    final detailPane = _selectedSymbol == null
        ? const _DiscoveryEmptyState()
        : SingleChildScrollView(
            key: const Key('marketsDetailScrollView'),
            padding: const EdgeInsets.all(AppSpacing.lg),
            child: MarketSymbolDetail(
                symbol: _selectedSymbol!, searchMeta: _selectedMeta),
          );

    if (!isWide) {
      return _selectedSymbol == null ? resultsPane : detailPane;
    }

    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SizedBox(width: 340, child: resultsPane),
        const VerticalDivider(color: AppColors.border, width: 1),
        Expanded(child: detailPane),
      ],
    );
  }

  Widget _buildResultsPane() {
    if (_error != null) {
      return Padding(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Text(_error!,
            style: const TextStyle(color: AppColors.negative, fontSize: 13)),
      );
    }

    if (_searchController.text.trim().isEmpty) {
      return const Padding(
        padding: EdgeInsets.all(AppSpacing.lg),
        child: Text(
          'Search for a symbol to view market data.',
          style: AppTypography.metricSubLabel,
        ),
      );
    }

    if (!_isSearching && _results.isEmpty) {
      return const Padding(
        padding: EdgeInsets.all(AppSpacing.lg),
        child: Text(
          'No symbols found for this search.',
          style: AppTypography.metricSubLabel,
        ),
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(
              AppSpacing.lg, AppSpacing.md, AppSpacing.lg, 0),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text('${_results.length} result(s)',
                  style: AppTypography.metricSubLabel),
              IconButton(
                key: const Key('marketsSortToggle'),
                tooltip: 'Toggle symbol sort',
                iconSize: 18,
                color: AppColors.textSecondary,
                icon: Icon(_sortBy == _SortBy.symbolAsc
                    ? Icons.arrow_upward
                    : Icons.arrow_downward),
                onPressed: () => setState(() {
                  _sortBy = _sortBy == _SortBy.symbolAsc
                      ? _SortBy.symbolDesc
                      : _SortBy.symbolAsc;
                }),
              ),
            ],
          ),
        ),
        Expanded(
          child: Material(
            type: MaterialType.transparency,
            child: ListView.separated(
              key: const Key('marketsResultsListView'),
              padding: const EdgeInsets.all(AppSpacing.lg),
              itemCount: _sortedResults.length,
              separatorBuilder: (_, __) =>
                  const Divider(color: AppColors.border, height: 1),
              itemBuilder: (context, index) {
                final result = _sortedResults[index];
                final isSelected = result.symbol == _selectedSymbol;
                return ListTile(
                  key: ValueKey('marketsSearchResult_${result.symbol}'),
                  selected: isSelected,
                  selectedTileColor: AppColors.surfaceElevated,
                  title: Text(result.symbol,
                      style: AppTypography.metricValue.copyWith(fontSize: 14)),
                  subtitle: Text(result.description,
                      style: AppTypography.metricSubLabel),
                  trailing: result.type.isNotEmpty
                      ? Text(result.type, style: AppTypography.metricSubLabel)
                      : null,
                  onTap: () => _selectSymbol(result),
                );
              },
            ),
          ),
        ),
      ],
    );
  }
}

class _DiscoveryEmptyState extends StatelessWidget {
  const _DiscoveryEmptyState();

  @override
  Widget build(BuildContext context) {
    return const Center(
      child: Padding(
        padding: EdgeInsets.all(AppSpacing.xxl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.search, size: 40, color: AppColors.textMuted),
            SizedBox(height: AppSpacing.md),
            Text(
              'Search for a symbol to view market data.',
              style: AppTypography.metricSubLabel,
              textAlign: TextAlign.center,
            ),
          ],
        ),
      ),
    );
  }
}
