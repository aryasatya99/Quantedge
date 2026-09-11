import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/market_data_status.dart';
import '../../domain/quote.dart';
import '../providers/market_data_provider.dart';

/// Dense ticker row for the Watchlist -- combines two EXISTING data
/// sources, neither of which is duplicated or replaced here:
///
/// - `quoteProvider` (REST GET /market-data/quote/{symbol}): the ONLY
///   source for `change`/`percentChange` -- these are NOT recomputed
///   from live trades anywhere in this widget, since there's no
///   previous-close baseline available client-side to do that
///   correctly. If the REST quote hasn't loaded/failed, change/%
///   change show "N/A" explicitly rather than being derived or
///   guessed.
/// - `liveTradeStreamProvider` (WebSocket): the freshest known price,
///   when connected -- falls back to the REST quote's price otherwise
///   (same precedence `combinedPriceProvider` already uses elsewhere;
///   NOT re-implemented as a new provider, just read directly here so
///   the row can also show which source is live vs. delayed).
class WatchlistRow extends ConsumerWidget {
  final String symbol;
  final String itemId;
  final VoidCallback onDelete;

  const WatchlistRow({
    super.key,
    required this.symbol,
    required this.itemId,
    required this.onDelete,
  });

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final liveTrade = ref.watch(liveTradeStreamProvider(symbol));
    final quoteAsync = ref.watch(quoteProvider(symbol));

    final lastTrade = liveTrade.valueOrNull;
    // Freshness-checked at build time (no per-row timer -- a Watchlist
    // can have many rows, and Riverpod already rebuilds this row on
    // every new real trade for an active symbol, which is the case
    // that matters most for the LIVE badge to be accurate).
    final isLive = lastTrade != null &&
        DateTime.now().difference(lastTrade.timestamp) < liveStaleAfter;
    final price = lastTrade?.price ?? quoteAsync.valueOrNull?.currentPrice;
    final quote = quoteAsync.valueOrNull;
    final hasQuoteError = quoteAsync.hasError && price == null;

    return LayoutBuilder(
      builder: (context, constraints) {
        final isWide = constraints.maxWidth >= 560;
        return Padding(
          padding: const EdgeInsets.symmetric(vertical: AppSpacing.sm),
          child: isWide
              ? _WideRow(
                  symbol: symbol,
                  price: price,
                  quote: quote,
                  isLive: isLive,
                  hasQuoteError: hasQuoteError,
                  onDelete: onDelete,
                )
              : _NarrowRow(
                  symbol: symbol,
                  price: price,
                  quote: quote,
                  isLive: isLive,
                  hasQuoteError: hasQuoteError,
                  onDelete: onDelete,
                ),
        );
      },
    );
  }
}

class _WideRow extends StatelessWidget {
  final String symbol;
  final double? price;
  final Quote? quote;
  final bool isLive;
  final bool hasQuoteError;
  final VoidCallback onDelete;

  const _WideRow({
    required this.symbol,
    required this.price,
    required this.quote,
    required this.isLive,
    required this.hasQuoteError,
    required this.onDelete,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(
          flex: 2,
          child: Row(
            children: [
              _FreshnessDot(isLive: isLive, hasPrice: price != null),
              const SizedBox(width: AppSpacing.sm),
              Text(symbol,
                  style: AppTypography.metricValue.copyWith(fontSize: 14)),
            ],
          ),
        ),
        Expanded(
          child: _PriceText(price: price),
        ),
        Expanded(
          child: _ChangeText(quote: quote, hasQuoteError: hasQuoteError),
        ),
        Expanded(
          child:
              _PercentChangeBadge(quote: quote, hasQuoteError: hasQuoteError),
        ),
        SizedBox(
          width: 40,
          child: IconButton(
            key: ValueKey('deleteWatchlistItem_$symbol'),
            icon: const Icon(Icons.delete_outline,
                size: 18, color: AppColors.textMuted),
            tooltip: 'Remove from watchlist',
            onPressed: onDelete,
          ),
        ),
      ],
    );
  }
}

class _NarrowRow extends StatelessWidget {
  final String symbol;
  final double? price;
  final Quote? quote;
  final bool isLive;
  final bool hasQuoteError;
  final VoidCallback onDelete;

  const _NarrowRow({
    required this.symbol,
    required this.price,
    required this.quote,
    required this.isLive,
    required this.hasQuoteError,
    required this.onDelete,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            _FreshnessDot(isLive: isLive, hasPrice: price != null),
            const SizedBox(width: AppSpacing.sm),
            Expanded(
                child: Text(symbol,
                    style: AppTypography.metricValue.copyWith(fontSize: 14))),
            IconButton(
              key: ValueKey('deleteWatchlistItem_$symbol'),
              icon: const Icon(Icons.delete_outline,
                  size: 18, color: AppColors.textMuted),
              tooltip: 'Remove from watchlist',
              onPressed: onDelete,
              padding: EdgeInsets.zero,
              constraints: const BoxConstraints(),
            ),
          ],
        ),
        const SizedBox(height: AppSpacing.xs),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            _PriceText(price: price),
            _ChangeText(quote: quote, hasQuoteError: hasQuoteError),
            _PercentChangeBadge(quote: quote, hasQuoteError: hasQuoteError),
          ],
        ),
      ],
    );
  }
}

class _FreshnessDot extends StatelessWidget {
  final bool isLive;
  final bool hasPrice;

  const _FreshnessDot({required this.isLive, required this.hasPrice});

  @override
  Widget build(BuildContext context) {
    if (!hasPrice) {
      return const SizedBox(
        height: 10,
        width: 10,
        child: CircularProgressIndicator(strokeWidth: 1.5),
      );
    }
    return Tooltip(
      message:
          isLive ? 'Live price (WebSocket)' : 'Delayed price (REST snapshot)',
      child: Icon(
        Icons.circle,
        size: 8,
        color: isLive ? AppColors.positive : AppColors.textMuted,
      ),
    );
  }
}

class _PriceText extends StatelessWidget {
  final double? price;

  const _PriceText({required this.price});

  @override
  Widget build(BuildContext context) {
    return Text(
      price != null ? '\$${price!.toStringAsFixed(2)}' : 'N/A',
      style: AppTypography.metricValue.copyWith(
        color: price != null ? AppColors.textPrimary : AppColors.textMuted,
      ),
    );
  }
}

class _ChangeText extends StatelessWidget {
  final Quote? quote;
  final bool hasQuoteError;

  const _ChangeText({required this.quote, required this.hasQuoteError});

  @override
  Widget build(BuildContext context) {
    final change = quote?.change;
    return Text(
      change != null
          ? '${change >= 0 ? '+' : ''}${change.toStringAsFixed(2)}'
          : 'N/A',
      style: TextStyle(
        fontFamily: 'monospace',
        fontSize: 13,
        fontWeight: FontWeight.w600,
        color:
            change != null ? AppColors.deltaColor(change) : AppColors.textMuted,
      ),
    );
  }
}

class _PercentChangeBadge extends StatelessWidget {
  final Quote? quote;
  final bool hasQuoteError;

  const _PercentChangeBadge({required this.quote, required this.hasQuoteError});

  @override
  Widget build(BuildContext context) {
    final percentChange = quote?.percentChange;
    if (percentChange == null) {
      return const Text(
        'N/A',
        style: TextStyle(
            fontFamily: 'monospace', fontSize: 13, color: AppColors.textMuted),
      );
    }
    final color = AppColors.deltaColor(percentChange);
    return Container(
      padding:
          const EdgeInsets.symmetric(horizontal: AppSpacing.sm, vertical: 2),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(4),
      ),
      child: Text(
        '${percentChange >= 0 ? '+' : ''}${percentChange.toStringAsFixed(2)}%',
        style: TextStyle(
            fontFamily: 'monospace',
            fontSize: 12,
            fontWeight: FontWeight.w700,
            color: color),
      ),
    );
  }
}
