import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/symbol_search_result.dart';
import '../providers/market_data_provider.dart';

class SearchSymbolDialog extends ConsumerStatefulWidget {
  const SearchSymbolDialog({super.key});

  @override
  ConsumerState<SearchSymbolDialog> createState() => _SearchSymbolDialogState();
}

class _SearchSymbolDialogState extends ConsumerState<SearchSymbolDialog> {
  final _searchController = TextEditingController();
  Timer? _debounce;
  List<SymbolSearchResult> _results = [];
  bool _isSearching = false;
  String? _error;

  @override
  void dispose() {
    _searchController.dispose();
    _debounce?.cancel();
    super.dispose();
  }

  void _onSearchChanged(String query) {
    _debounce?.cancel();
    if (query.trim().isEmpty) {
      setState(() => _results = []);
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
      setState(() => _results = results);
    } catch (e) {
      setState(() => _error = 'Search failed: $e');
    } finally {
      setState(() => _isSearching = false);
    }
  }

  Future<void> _addSymbol(String symbol) async {
    try {
      await ref.read(watchlistProvider.notifier).addSymbol(symbol);
      if (mounted) Navigator.of(context).pop();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Failed to add symbol: $e')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Dialog(
      backgroundColor: AppColors.surfaceElevated,
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 450, maxHeight: 500),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text(
                'Search Symbol',
                style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                    color: AppColors.textPrimary),
              ),
              const SizedBox(height: AppSpacing.md),
              TextField(
                controller: _searchController,
                autofocus: true,
                style: const TextStyle(color: AppColors.textPrimary),
                decoration: InputDecoration(
                  hintText: 'e.g. AAPL, Tesla, BINANCE:BTCUSDT',
                  hintStyle: const TextStyle(color: AppColors.textMuted),
                  prefixIcon:
                      const Icon(Icons.search, color: AppColors.textMuted),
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
                  suffixIcon: _isSearching
                      ? const Padding(
                          padding: EdgeInsets.all(12.0),
                          child: SizedBox(
                            height: 16,
                            width: 16,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          ),
                        )
                      : null,
                ),
                onChanged: _onSearchChanged,
              ),
              const SizedBox(height: AppSpacing.md),
              if (_error != null)
                Text(_error!,
                    style: const TextStyle(
                        color: AppColors.negative, fontSize: 13)),
              Flexible(
                child: ListView.separated(
                  shrinkWrap: true,
                  itemCount: _results.length,
                  separatorBuilder: (context, index) =>
                      const Divider(color: AppColors.border, height: 1),
                  itemBuilder: (context, index) {
                    final result = _results[index];
                    return ListTile(
                      key: ValueKey('symbolSearchResult_${result.symbol}'),
                      title: Text(result.symbol,
                          style:
                              AppTypography.metricValue.copyWith(fontSize: 14)),
                      subtitle: Text(result.description,
                          style: AppTypography.metricSubLabel),
                      trailing: const Icon(Icons.add_circle_outline,
                          color: AppColors.accentBlue),
                      onTap: () => _addSymbol(result.symbol),
                    );
                  },
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
