import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/widgets/search_field_decoration.dart';

/// Kategori/sumber/simbol yang didukung dataset demo backend saat ini
/// (lihat StaticNewsProvider) -- opsi filter dibatasi ke yang benar-benar
/// bisa menghasilkan hasil, mengikuti pola yang sama dengan
/// EconomicCalendarPage (_availableCountries/_availableCurrencies).
const List<String> availableNewsCategories = [
  'Central Banks',
  'Technology',
  'Equities',
  'Crypto',
  'Commodities',
  'Currencies',
  'Macro',
];
const List<String> availableNewsSources = [
  'Reuters',
  'Bloomberg',
  'CNBC',
  'MarketWatch',
  'Financial Times',
  'CoinDesk',
];
const List<String> availableNewsSymbols = [
  'AAPL',
  'TSLA',
  'MSFT',
  'NVDA',
  'AMZN',
  'BTC',
  'ETH',
];

class NewsSearchBar extends StatelessWidget {
  final TextEditingController controller;
  final ValueChanged<String> onSubmitted;
  final VoidCallback onRefresh;

  const NewsSearchBar({
    super.key,
    required this.controller,
    required this.onSubmitted,
    required this.onRefresh,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(
          AppSpacing.lg, 0, AppSpacing.lg, AppSpacing.sm),
      child: Row(
        children: [
          Expanded(
            child: TextField(
              key: const Key('newsSearchField'),
              controller: controller,
              style:
                  const TextStyle(color: AppColors.textPrimary, fontSize: 13),
              decoration: searchFieldDecoration(hintText: 'Search news...'),
              onSubmitted: onSubmitted,
              textInputAction: TextInputAction.search,
            ),
          ),
          const SizedBox(width: AppSpacing.sm),
          IconButton(
            tooltip: 'Refresh',
            onPressed: onRefresh,
            icon: const Icon(Icons.refresh, color: AppColors.textSecondary),
          ),
        ],
      ),
    );
  }
}

class NewsFilterBar extends StatelessWidget {
  final String? category;
  final String? source;
  final String? symbol;
  final ValueChanged<String?> onCategoryChanged;
  final ValueChanged<String?> onSourceChanged;
  final ValueChanged<String?> onSymbolChanged;

  const NewsFilterBar({
    super.key,
    required this.category,
    required this.source,
    required this.symbol,
    required this.onCategoryChanged,
    required this.onSourceChanged,
    required this.onSymbolChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg, vertical: AppSpacing.xs),
      child: SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: Row(
          children: [
            _FilterDropdown(
              key: const Key('categoryFilterDropdown'),
              hint: 'Category',
              value: category,
              items: availableNewsCategories,
              onChanged: onCategoryChanged,
            ),
            const SizedBox(width: AppSpacing.sm),
            _FilterDropdown(
              key: const Key('sourceFilterDropdown'),
              hint: 'Source',
              value: source,
              items: availableNewsSources,
              onChanged: onSourceChanged,
            ),
            const SizedBox(width: AppSpacing.sm),
            _FilterDropdown(
              key: const Key('symbolFilterDropdown'),
              hint: 'Symbol',
              value: symbol,
              items: availableNewsSymbols,
              onChanged: onSymbolChanged,
            ),
          ],
        ),
      ),
    );
  }
}

class _FilterDropdown extends StatelessWidget {
  final String hint;
  final String? value;
  final List<String> items;
  final ValueChanged<String?> onChanged;

  const _FilterDropdown({
    super.key,
    required this.hint,
    required this.value,
    required this.items,
    required this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return DropdownMenu<String?>(
      width: 150,
      hintText: hint,
      initialSelection: value,
      textStyle: const TextStyle(color: AppColors.textPrimary, fontSize: 13),
      menuStyle: MenuStyle(
        backgroundColor: WidgetStateProperty.all(AppColors.surfaceElevated),
      ),
      inputDecorationTheme: InputDecorationTheme(
        isDense: true,
        filled: true,
        fillColor: AppColors.surface,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(8),
          borderSide: const BorderSide(color: AppColors.border),
        ),
      ),
      dropdownMenuEntries: [
        const DropdownMenuEntry(value: null, label: 'All'),
        ...items.map((item) => DropdownMenuEntry(value: item, label: item)),
      ],
      onSelected: onChanged,
    );
  }
}
