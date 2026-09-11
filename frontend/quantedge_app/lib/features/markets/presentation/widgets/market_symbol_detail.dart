import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../../core/widgets/kpi_grid.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../../market_data/domain/market_data_status.dart';
import '../../../market_data/domain/price_bar.dart';
import '../../../market_data/domain/quote.dart';
import '../../../market_data/domain/symbol_search_result.dart';
import '../../../market_data/presentation/providers/market_data_provider.dart';
import 'market_price_chart.dart';

/// Detail panel untuk satu symbol yang dipilih dari search -- REAL
/// quote (`quoteProvider`), REAL live price (`liveTradeStreamProvider`,
/// SAMA infra WebSocket dengan Watchlist, tidak diduplikasi), dan REAL
/// historical bars (`historicalPricesProvider`). 52-week range dihitung
/// murni dari bar historis yang benar-benar diambil -- ditandai
/// eksplisit "(calculated)", BUKAN field dari backend.
class MarketSymbolDetail extends ConsumerStatefulWidget {
  final String symbol;
  final SymbolSearchResult? searchMeta;

  const MarketSymbolDetail({super.key, required this.symbol, this.searchMeta});

  @override
  ConsumerState<MarketSymbolDetail> createState() => _MarketSymbolDetailState();
}

class _MarketSymbolDetailState extends ConsumerState<MarketSymbolDetail> {
  Timer? _staleCheckTimer;
  Timer? _historicalRefreshTimer;
  ChartTimeframe _timeframe = ChartTimeframe.daily;

  @override
  void initState() {
    super.initState();
    // Purely re-evaluates elapsed time since the last REAL trade so the
    // LIVE badge honestly downgrades to DELAYED once trades stop
    // arriving -- this timer NEVER changes any price, only forces a
    // rebuild to re-run `marketDataStatusFor()` against `DateTime.now()`.
    _staleCheckTimer = Timer.periodic(const Duration(seconds: 3), (_) {
      if (mounted) setState(() {});
    });
    // historicalPricesProvider fetches ONCE per (symbol, timeframe) and
    // is never refetched on its own. For intraday timeframes the fetch
    // window is short (6h for 1m, 2 days for 5m -- see
    // historicalPricesProvider's `lookback`), so it goes stale within a
    // single session: the live candle merge in MarketPriceChart only
    // ever compares against that frozen last historical bar, so once
    // "now" drifts more than one bucket past it, every closed bucket in
    // between is silently dropped, looking like missing/frozen candles.
    // Periodically invalidating re-fetches a fresh window so history
    // and the live candle stay in sync.
    _historicalRefreshTimer = Timer.periodic(const Duration(seconds: 30), (_) {
      if (mounted) {
        ref.invalidate(historicalPricesProvider((widget.symbol, _timeframe)));
      }
    });
  }

  @override
  void dispose() {
    _staleCheckTimer?.cancel();
    _historicalRefreshTimer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final symbol = widget.symbol;
    final searchMeta = widget.searchMeta;
    final isIdxSymbol = symbol.startsWith('IDX:');
    final quoteAsync = ref.watch(quoteProvider(symbol));
    final liveTrade = ref.watch(liveTradeStreamProvider(symbol));
    final wsError = ref.watch(marketDataWsErrorProvider(symbol));
    final historicalAsync =
        ref.watch(historicalPricesProvider((symbol, _timeframe)));
    final liveCandleAsync =
        ref.watch(liveCandleStreamProvider((symbol, _timeframe)));

    final lastTrade = liveTrade.valueOrNull;
    // Symbol tanpa provider real-time yang terkonfigurasi (mis. IDX,
    // ditandai backend lewat pesan error UNSUPPORTED_MARKET) SELALU
    // UNAVAILABLE -- tidak pernah ditampilkan LIVE/DELAYED dari data
    // symbol lain yang kebetulan masih ada di state.
    final status = (isIdxSymbol || wsError.hasValue)
        ? MarketDataStatus.unavailable
        : marketDataStatusFor(
            lastTradeTimestamp: lastTrade?.timestamp,
            hasAnyRealPrice: lastTrade != null || quoteAsync.hasValue,
            now: DateTime.now(),
          );
    final livePrice = lastTrade?.price;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Text(symbol,
                          style:
                              AppTypography.metricValue.copyWith(fontSize: 22)),
                      const SizedBox(width: AppSpacing.sm),
                      _StatusBadge(status: status),
                    ],
                  ),
                  if (searchMeta != null &&
                      searchMeta.description.isNotEmpty) ...[
                    const SizedBox(height: 2),
                    Text(searchMeta.description,
                        style: AppTypography.metricSubLabel),
                  ],
                  if (searchMeta != null && searchMeta.type.isNotEmpty) ...[
                    const SizedBox(height: 2),
                    Text('Type: ${searchMeta.type}',
                        style: AppTypography.metricSubLabel),
                  ],
                ],
              ),
            ),
          ],
        ),
        const SizedBox(height: AppSpacing.lg),
        isIdxSymbol
            ? const _ErrorBox(
                message: 'UNAVAILABLE -- no real-time/historical provider '
                    'configured for Indonesian (IDX) equities.',
                detail:
                    'This is an honest capability gap, not a bug: QuantEdge '
                    'never fabricates IDX prices. See MarketSegment/'
                    'UnsupportedMarketError in the backend.',
              )
            : quoteAsync.when(
                data: (quote) =>
                    _QuoteSummary(quote: quote, livePrice: livePrice),
                loading: () => const Padding(
                  padding: EdgeInsets.symmetric(vertical: AppSpacing.xl),
                  child: Center(child: CircularProgressIndicator()),
                ),
                error: (error, _) => _ErrorBox(
                    message: 'Unable to load quote for $symbol.',
                    detail: '$error'),
              ),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'Price Chart',
          trailing: _TimeframeSelector(
            selected: _timeframe,
            onChanged: (tf) {
              debugPrint('[Chart] TIMEFRAME CHANGE\n'
                  'old=${_timeframe.wsTimeframe}\n'
                  'new=${tf.wsTimeframe}');
              setState(() => _timeframe = tf);
            },
          ),
          child: SizedBox(
            // Taller than before to fit the chart-type toggle + right
            // price axis + bottom time axis + volume panel (~75/25
            // price/volume split) added to MarketPriceChart, not just
            // the bare candlestick plot area.
            height: 340,
            child: isIdxSymbol
                ? const Center(
                    child: Text('UNAVAILABLE for IDX symbols.',
                        style: AppTypography.metricSubLabel))
                : historicalAsync.when(
                    skipLoadingOnReload: true,
                    data: (history) => MarketPriceChart(
                      key: ValueKey('$symbol-${_timeframe.name}'),
                      bars: history.bars,
                      liveCandle: liveCandleAsync.valueOrNull,
                      timeframe: _timeframe,
                    ),
                    loading: () =>
                        const Center(child: CircularProgressIndicator()),
                    error: (error, _) => _ErrorBox(
                      message: 'Unable to load historical prices for $symbol.',
                      detail: '$error',
                    ),
                  ),
          ),
        ),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: '52W Range (calculated)',
          child: historicalAsync.when(
            skipLoadingOnReload: true,
            data: (history) => _FiftyTwoWeekRange(bars: history.bars),
            loading: () => const Padding(
              padding: EdgeInsets.symmetric(vertical: AppSpacing.md),
              child: Center(child: CircularProgressIndicator()),
            ),
            error: (error, _) => const Text(
              'Unavailable -- historical data failed to load.',
              style: AppTypography.metricSubLabel,
            ),
          ),
        ),
      ],
    );
  }
}

/// Honest data-freshness badge -- LIVE is shown ONLY while a REAL
/// trade was received within [liveStaleAfter] (see
/// `marketDataStatusFor`); once trades stop arriving it downgrades to
/// DELAYED (still a real price -- the last live tick or REST quote --
/// just not a fresh one), never staying "LIVE" merely because the
/// WebSocket connection is still open.
class _TimeframeSelector extends StatelessWidget {
  final ChartTimeframe selected;
  final ValueChanged<ChartTimeframe> onChanged;

  const _TimeframeSelector({required this.selected, required this.onChanged});

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 4,
      children: ChartTimeframe.values.map((tf) {
        final isSelected = tf == selected;
        return GestureDetector(
          onTap: () => onChanged(tf),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
            decoration: BoxDecoration(
              color: isSelected
                  ? AppColors.textPrimary.withValues(alpha: 0.1)
                  : Colors.transparent,
              borderRadius: BorderRadius.circular(4),
            ),
            child: Text(
              tf.wsTimeframe,
              style: TextStyle(
                fontSize: 11,
                fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                color: isSelected ? AppColors.textPrimary : AppColors.textMuted,
              ),
            ),
          ),
        );
      }).toList(),
    );
  }
}

/// Honest data-freshness badge -- LIVE only while a real trade arrived
/// recently, DELAYED while a real (but not fresh) price exists, and
/// UNAVAILABLE when no provider serves real data for this symbol at all
/// (e.g. IDX today) -- never fabricated to look better than reality.
class _StatusBadge extends StatelessWidget {
  final MarketDataStatus status;

  const _StatusBadge({required this.status});

  @override
  Widget build(BuildContext context) {
    final isLive = status == MarketDataStatus.live;
    final isUnavailable = status == MarketDataStatus.unavailable;
    final color = isLive
        ? AppColors.positive
        : isUnavailable
            ? AppColors.negative
            : AppColors.textMuted;
    final label = isLive ? 'LIVE' : (isUnavailable ? 'UNAVAILABLE' : 'DELAYED');

    return Tooltip(
      message: isLive
          ? 'A real trade was received from the provider within the last '
              '${liveStaleAfter.inSeconds}s.'
          : isUnavailable
              ? 'No provider is configured to serve real data for this symbol.'
              : 'No real trade received recently -- showing the last known real price.',
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(4),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.circle, size: 7, color: color),
            const SizedBox(width: 4),
            Text(label,
                style: TextStyle(
                    fontSize: 10, fontWeight: FontWeight.w700, color: color)),
          ],
        ),
      ),
    );
  }
}

class _QuoteSummary extends StatelessWidget {
  final Quote quote;
  final double? livePrice;

  const _QuoteSummary({required this.quote, required this.livePrice});

  @override
  Widget build(BuildContext context) {
    final price = livePrice ?? quote.currentPrice;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        KpiGrid(
          maxColumns: 4,
          cards: [
            KpiCard(
              label: 'Price',
              value: '\$${price.toStringAsFixed(2)}',
              deltaLabel:
                  '${quote.change >= 0 ? '+' : ''}${quote.change.toStringAsFixed(2)} '
                  '(${quote.percentChange >= 0 ? '+' : ''}${quote.percentChange.toStringAsFixed(2)}%)',
              deltaValue: quote.change,
              accentColor: AppColors.deltaColor(quote.change),
            ),
            KpiCard(
                label: 'Open',
                value: '\$${quote.openPriceToday.toStringAsFixed(2)}'),
            KpiCard(
                label: 'High',
                value: '\$${quote.highPriceToday.toStringAsFixed(2)}'),
            KpiCard(
                label: 'Low',
                value: '\$${quote.lowPriceToday.toStringAsFixed(2)}'),
          ],
        ),
        const SizedBox(height: AppSpacing.lg),
        SectionCard(
          title: 'Quote Detail',
          child: Column(
            children: [
              MetricRow(
                  label: 'Previous Close',
                  value: '\$${quote.previousClose.toStringAsFixed(2)}'),
              const Divider(color: AppColors.border, height: 20),
              MetricRow(
                label: 'Timestamp',
                value: quote.timestamp
                    .toIso8601String()
                    .replaceFirst('T', '  ')
                    .substring(0, 19),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _FiftyTwoWeekRange extends StatelessWidget {
  final List<PriceBar> bars;

  const _FiftyTwoWeekRange({required this.bars});

  @override
  Widget build(BuildContext context) {
    if (bars.isEmpty) {
      return const Text(
        'Unavailable -- no historical bars returned for this symbol.',
        style: AppTypography.metricSubLabel,
      );
    }

    final closes = bars.map((b) => b.close);
    final low = closes.reduce((a, b) => a < b ? a : b);
    final high = closes.reduce((a, b) => a > b ? a : b);

    return Row(
      children: [
        Expanded(
          child: MetricRow(
              label: 'Low',
              value: '\$${low.toStringAsFixed(2)}',
              valueColor: AppColors.negative),
        ),
        Expanded(
          child: MetricRow(
              label: 'High',
              value: '\$${high.toStringAsFixed(2)}',
              valueColor: AppColors.positive),
        ),
      ],
    );
  }
}

class _ErrorBox extends StatelessWidget {
  final String message;
  final String detail;

  const _ErrorBox({required this.message, required this.detail});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.error_outline,
                  size: 18, color: AppColors.negative),
              const SizedBox(width: AppSpacing.sm),
              Expanded(
                child: Text(
                  message,
                  style: const TextStyle(
                      color: AppColors.textPrimary,
                      fontWeight: FontWeight.w600),
                ),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.xs),
          Text(detail, style: AppTypography.metricSubLabel),
        ],
      ),
    );
  }
}
