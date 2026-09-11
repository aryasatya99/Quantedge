import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../market_data/presentation/providers/combined_price_provider.dart';

/// "Market Overview" -- restyle dari widget existing di Dashboard
/// LAMA (`_MarketOverviewCard`, sebelum redesign ini), yang menampilkan
/// harga live BTC/ETH lewat `combinedPriceProvider` (WebSocket +
/// REST fallback) yang SUDAH ADA. DIPERTAHANKAN di sini (bukan
/// dihapus) supaya fungsionalitas harga live tidak hilang saat
/// redesign visual Dashboard -- HANYA styling yang berubah.
class DashboardMarketOverviewCard extends ConsumerWidget {
  const DashboardMarketOverviewCard({super.key});

  static const List<String> _symbols = ['BINANCE:BTCUSDT', 'BINANCE:ETHUSDT'];

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Container(
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(color: AppColors.border),
        borderRadius: BorderRadius.circular(10),
      ),
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('MARKET OVERVIEW', style: AppTypography.sectionLabel),
          const SizedBox(height: AppSpacing.md),
          ..._symbols.map((symbol) => Padding(
                padding: const EdgeInsets.only(bottom: AppSpacing.sm),
                child: _PriceRow(symbol: symbol),
              )),
        ],
      ),
    );
  }
}

class _PriceRow extends ConsumerWidget {
  final String symbol;

  const _PriceRow({required this.symbol});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final price = ref.watch(combinedPriceProvider(symbol));

    return Row(
      children: [
        Expanded(
          child: Text(
            symbol.replaceFirst('BINANCE:', ''),
            style: const TextStyle(
                color: AppColors.textSecondary,
                fontSize: 13,
                fontWeight: FontWeight.w500),
          ),
        ),
        price == null
            ? const SizedBox(
                height: 14,
                width: 14,
                child: CircularProgressIndicator(strokeWidth: 2),
              )
            : Text('\$${price.toStringAsFixed(2)}',
                style: AppTypography.metricValue),
      ],
    );
  }
}
