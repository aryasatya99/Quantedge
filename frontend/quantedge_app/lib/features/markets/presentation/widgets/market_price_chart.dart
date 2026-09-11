import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../market_data/domain/live_candle.dart';
import '../../../market_data/domain/price_bar.dart';

/// How many candles to show by default when a chart first mounts (or
/// switches symbol/timeframe), before the user zooms/pans. Intraday
/// timeframes default to a readable ~90-candle window instead of
/// dumping the whole fetched lookback (which is what made 1m/5m
/// collapse into unreadable slivers); daily gets a longer window since
/// each candle already represents a full trading day.
int _defaultVisibleCandles(ChartTimeframe timeframe) {
  switch (timeframe) {
    case ChartTimeframe.daily:
      return 120;
    case ChartTimeframe.oneMinute:
    case ChartTimeframe.fiveMinute:
    case ChartTimeframe.fifteenMinute:
    case ChartTimeframe.thirtyMinute:
    case ChartTimeframe.oneHour:
    case ChartTimeframe.fourHour:
      return 90;
  }
}

const int _kMinVisibleCandles = 5;
const double _kRightAxisWidth = 58;
const double _kBottomAxisHeight = 18;
const double _kPriceVolumeGap = 4;

/// Chart rendering mode -- purely a presentation choice over the SAME
/// merged bars (`bars` + live candle); switching never triggers a
/// re-fetch, since neither mode needs different data.
enum ChartRenderType { candlestick, line }

String _formatPriceAxisLabel(double price) {
  if (price >= 1000) return price.toStringAsFixed(0);
  if (price >= 1) return price.toStringAsFixed(2);
  return price.toStringAsFixed(4);
}

String _formatVolumeLabel(num volume) {
  if (volume >= 1000000000) {
    return '${(volume / 1000000000).toStringAsFixed(2)}B';
  }
  if (volume >= 1000000) return '${(volume / 1000000).toStringAsFixed(2)}M';
  if (volume >= 1000) return '${(volume / 1000).toStringAsFixed(1)}K';
  return volume.toStringAsFixed(0);
}

const List<String> _kMonthAbbrev = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
]; // ignore: prefer_const_literals_to_create_immutables

String _formatTimeAxisLabel(DateTime date, ChartTimeframe timeframe) {
  switch (timeframe) {
    case ChartTimeframe.daily:
      return _kMonthAbbrev[date.month - 1];
    case ChartTimeframe.oneMinute:
    case ChartTimeframe.fiveMinute:
    case ChartTimeframe.fifteenMinute:
    case ChartTimeframe.thirtyMinute:
    case ChartTimeframe.oneHour:
    case ChartTimeframe.fourHour:
      return '${date.hour.toString().padLeft(2, '0')}:'
          '${date.minute.toString().padLeft(2, '0')}';
  }
}

/// Merges the one live (still-forming or just-closed) candle from the
/// WebSocket into the historical bar list -- extracted as a top-level,
/// widget-free function (was a private State method) so it can be unit
/// tested directly rather than only indirectly through widget pumping.
///
/// Three cases, by comparing `live.bucketStart` against the LAST
/// historical bar's `date` (both are UTC-epoch bucket-start timestamps
/// using the same timeframe convention, so an exact match means "same
/// bucket"):
/// - Same bucket as the last historical bar -> REPLACE it (the bar is
///   still forming; the live candle is the more current view of it).
/// - Strictly after the last historical bar -> APPEND (a new bucket has
///   opened; the previous one is now closed and historically final).
/// - Strictly BEFORE the last historical bar -> DROP the live candle
///   entirely (M22 Phase 2 fix). This happens when
///   `_historicalRefreshTimer` (in MarketSymbolDetail) refetches and
///   the REST response already contains a closed bar for a bucket the
///   WebSocket candle stream hasn't caught up to advertising yet as
///   closed/next. Without this guard, the stale live candle would be
///   appended AFTER the newer historical bar, breaking the
///   strictly-increasing-by-date ordering `mergedBars` (and therefore
///   the chart's index-based X axis) depends on.
List<PriceBar> mergeLiveCandleIntoBars(List<PriceBar> bars, LiveCandle? live) {
  final mergedBars = List<PriceBar>.from(bars);
  if (live == null) return mergedBars;

  if (mergedBars.isNotEmpty && live.bucketStart.isBefore(mergedBars.last.date)) {
    debugPrint('[ChartMerge] DROP stale live candle bucket=${live.bucketStart} '
        '(already superseded by historical bar at ${mergedBars.last.date})');
    return mergedBars;
  }

  final isSameBucketAsLastBar = mergedBars.isNotEmpty &&
      mergedBars.last.date.isAtSameMomentAs(live.bucketStart);
  final livePriceBar = PriceBar(
    date: live.bucketStart,
    open: live.open,
    high: live.high,
    low: live.low,
    close: live.close,
    adjustedClose: null,
    volume: live.volume.round(),
  );
  if (isSameBucketAsLastBar) {
    mergedBars[mergedBars.length - 1] = livePriceBar;
    // Step 3 of the realtime chain: "chart updated" -- runs on every
    // single build() this widget does in response to a new liveCandle
    // (StreamProvider emission -> ref.watch rebuild -> build() -> this
    // merge call), never deferred to a timer/next frame/refetch.
    debugPrint(
        '[ChartMerge] UPDATE current candle bucket=${live.bucketStart} '
        'close=${livePriceBar.close} high=${livePriceBar.high} low=${livePriceBar.low}');
  } else {
    mergedBars.add(livePriceBar);
    debugPrint('[ChartMerge] NEW candle bucket=${live.bucketStart} '
        'open=${livePriceBar.open} (previous bucket closed)');
  }
  return mergedBars;
}

/// Candlestick/line chart harga historis + live untuk satu symbol --
/// dibangun dari bar OHLCV REAL (GET /market-data/historical). Setiap
/// candle contains real open/high/low/close/volume, TIDAK PERNAH
/// digambar dari satu titik harga saja.
///
/// `liveCandle` (opsional) adalah candle live TERKINI dari WebSocket
/// (`liveCandleStreamProvider`, dibangun backend HANYA dari trade real
/// -- lihat LiveCandleAggregator) -- kalau bucket waktunya sama dengan
/// bar historis terakhir, MENGGANTIKAN bar itu (bar itu masih
/// terbentuk); kalau bucket-nya baru, ditambahkan sebagai candle
/// tambahan di ujung kanan. Tidak pernah menggambar candle dari harga
/// yang di-fabricate.
///
/// The chart always renders one spot per merged bar (so the underlying
/// OHLC data is never sliced or distorted) in BOTH render modes; zoom/pan
/// only change which slice of that data is *visible* (`minX`/`maxX`)
/// and how wide each candle body/volume bar is drawn. Candlestick and
/// line modes, and the volume panel, all read the SAME `mergedBars` --
/// no separate fetch, no separate data source.
class MarketPriceChart extends StatefulWidget {
  final List<PriceBar> bars;
  final LiveCandle? liveCandle;
  final ChartTimeframe timeframe;

  const MarketPriceChart({
    super.key,
    required this.bars,
    this.liveCandle,
    this.timeframe = ChartTimeframe.daily,
  });

  @override
  State<MarketPriceChart> createState() => _MarketPriceChartState();
}

class _MarketPriceChartState extends State<MarketPriceChart> {
  // Chart-type is purely local presentation state -- switching it never
  // touches `widget.bars`/providers, so it never triggers a re-fetch.
  ChartRenderType _chartType = ChartRenderType.candlestick;

  double? _minX;
  double? _maxX;
  int _lastTotal = 0;
  double _lastPanZoomScale = 1.0;
  int? _dragPointerId;
  Offset? _lastDragPosition;

  @override
  void didUpdateWidget(MarketPriceChart oldWidget) {
    super.didUpdateWidget(oldWidget);
    // A timeframe switch (or the first bar's timestamp changing, which
    // only happens when the caller swapped in an entirely different
    // history -- e.g. a new symbol reusing this State without a new
    // Key) makes the previous zoom/pan window meaningless: reset to a
    // fresh default window instead of misinterpreting the new data as
    // "candles appended" or "candles removed".
    final firstDateChanged = widget.bars.isNotEmpty &&
        oldWidget.bars.isNotEmpty &&
        !widget.bars.first.date.isAtSameMomentAs(oldWidget.bars.first.date);
    if (oldWidget.timeframe != widget.timeframe || firstDateChanged) {
      _minX = null;
      _maxX = null;
      _lastTotal = 0;
    }
  }

  List<PriceBar> _mergeBars() => mergeLiveCandleIntoBars(widget.bars, widget.liveCandle);

  /// Resets the visible window to the default "recent window" for the
  /// current timeframe, anchored to the most recent candle.
  void _resetWindow(int total) {
    final desired = _defaultVisibleCandles(widget.timeframe);
    final count = desired < total ? desired : total;
    final endX = (total - 1).toDouble();
    final startX = (total - count).toDouble();
    _minX = (startX - 0.5).clamp(-0.5, double.infinity);
    _maxX = endX + 0.5;
  }

  void _syncWindow(int total) {
    if (total == 0) {
      _minX = null;
      _maxX = null;
      _lastTotal = 0;
      return;
    }
    if (_minX == null || _maxX == null || _lastTotal == 0) {
      _resetWindow(total);
      _lastTotal = total;
      return;
    }
    if (total == _lastTotal) {
      // Same candle count -- e.g. the live candle just updated the
      // still-forming last bar in place. Keep the user's pan/zoom
      // exactly where it is.
      return;
    }
    // A brand-new candle bucket was appended. If the user was already
    // looking at the right (latest) edge, slide the window forward by
    // the same amount so the new candle comes into view without
    // changing how many candles are visible. If they had panned back
    // into history, leave their absolute window alone -- the new
    // candle simply exists further to the right, off-screen.
    final grew = total - _lastTotal;
    final wasFollowingLatest = _maxX! >= (_lastTotal - 1) - 0.5;
    if (wasFollowingLatest && grew > 0) {
      _minX = _minX! + grew;
      _maxX = _maxX! + grew;
    }
    _lastTotal = total;
    _clampWindow(total);
  }

  void _clampWindow(int total) {
    if (_minX == null || _maxX == null) return;
    final lowerBound = -0.5;
    final upperBound = total - 0.5;
    final minWidth = _kMinVisibleCandles.toDouble() < total
        ? _kMinVisibleCandles.toDouble()
        : total.toDouble();
    final maxWidth = total.toDouble();
    var width = _maxX! - _minX!;
    width = width < minWidth ? minWidth : (width > maxWidth ? maxWidth : width);
    var minX = _minX!;
    var maxX = minX + width;
    if (minX < lowerBound) {
      minX = lowerBound;
      maxX = minX + width;
    }
    if (maxX > upperBound) {
      maxX = upperBound;
      minX = maxX - width;
      if (minX < lowerBound) minX = lowerBound;
    }
    _minX = minX;
    _maxX = maxX;
  }

  void _zoomAt({
    required double focalLocalX,
    required double boxWidth,
    required double scaleFactor,
    required int total,
  }) {
    if (_minX == null || _maxX == null || boxWidth <= 0) return;
    final width = _maxX! - _minX!;
    final ratio = (focalLocalX / boxWidth).clamp(0.0, 1.0);
    final dataAtFocal = _minX! + ratio * width;
    final minWidth = _kMinVisibleCandles.toDouble() < total
        ? _kMinVisibleCandles.toDouble()
        : total.toDouble();
    final maxWidth = total.toDouble();
    var newWidth = width / scaleFactor;
    newWidth = newWidth < minWidth
        ? minWidth
        : (newWidth > maxWidth ? maxWidth : newWidth);
    _minX = dataAtFocal - ratio * newWidth;
    _maxX = _minX! + newWidth;
    _clampWindow(total);
  }

  void _panByPixels(double dxPixels, double boxWidth, int total) {
    if (_minX == null || _maxX == null || boxWidth <= 0) return;
    final width = _maxX! - _minX!;
    final dataPerPixel = width / boxWidth;
    final dx = dxPixels * dataPerPixel;
    _minX = _minX! - dx;
    _maxX = _maxX! - dx;
    _clampWindow(total);
  }

  @override
  Widget build(BuildContext context) {
    final mergedBars = _mergeBars();

    if (mergedBars.isEmpty) {
      return const _ChartEmptyState();
    }

    _syncWindow(mergedBars.length);

    final minX = _minX!;
    final maxX = _maxX!;
    final visibleStart = minX.floor().clamp(0, mergedBars.length - 1);
    final visibleEnd = maxX.ceil().clamp(0, mergedBars.length - 1);
    final visibleBars = mergedBars.sublist(visibleStart, visibleEnd + 1);
    final visibleCandleCount = (maxX - minX).clamp(1.0, double.infinity);

    final lows = visibleBars.map((b) => b.low);
    final highs = visibleBars.map((b) => b.high);
    final minY = lows.reduce((a, b) => a < b ? a : b);
    final maxY = highs.reduce((a, b) => a > b ? a : b);
    final padding = (maxY - minY) > 0
        ? (maxY - minY) * 0.1
        : (minY.abs() * 0.01).clamp(0.01, double.infinity);
    final plotMinY = minY - padding;
    final plotMaxY = maxY + padding;

    final maxVolume = visibleBars.fold<double>(
        0, (acc, b) => b.volume > acc ? b.volume.toDouble() : acc);

    final currentPrice = mergedBars.last.close;
    final currentPriceIsUp = mergedBars.length < 2 ||
        currentPrice >= mergedBars[mergedBars.length - 2].close;

    // Labels only every few candles so they never overlap at any zoom
    // level; recomputed from how many candles are actually visible.
    final labelStep =
        (visibleCandleCount / 4).clamp(1, double.infinity).roundToDouble();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            _ChartTypeToggle(
              selected: _chartType,
              onChanged: (type) => setState(() => _chartType = type),
            ),
          ],
        ),
        const SizedBox(height: 6),
        Expanded(
          child: LayoutBuilder(builder: (context, constraints) {
            final totalHeight = constraints.maxHeight;
            final volumeHeight = (totalHeight * 0.22).clamp(28.0, 64.0);
            final priceHeight = (totalHeight - volumeHeight - _kPriceVolumeGap)
                .clamp(60.0, double.infinity);
            final plotWidth = (constraints.maxWidth - _kRightAxisWidth)
                .clamp(1.0, double.infinity);
            final pixelsPerCandle = plotWidth / visibleCandleCount;
            final bodyWidth = pixelsPerCandle.clamp(1.5, 22.0) * 0.62;
            final lineWidth = pixelsPerCandle < 4 ? 0.6 : 1.0;

            double yToPixel(double value, double areaHeight) {
              final range = plotMaxY - plotMinY;
              if (range <= 0) return areaHeight / 2;
              return areaHeight * (1 - (value - plotMinY) / range);
            }

            // A raw Listener (not GestureDetector) is used for pan/zoom so it
            // never competes in the gesture arena with fl_chart's own
            // internal tap recognizer (which drives the OHLC tooltip) --
            // both simply observe the same pointer events independently.
            return Listener(
              onPointerSignal: (event) {
                if (event is PointerScrollEvent) {
                  final dy = event.scrollDelta.dy;
                  final dx = event.scrollDelta.dx;
                  setState(() {
                    if (dy.abs() >= dx.abs()) {
                      // Mouse wheel / vertical trackpad scroll -- zoom.
                      final scaleFactor = (1 - dy * 0.0015).clamp(0.5, 1.5);
                      _zoomAt(
                        focalLocalX: event.localPosition.dx,
                        boxWidth: plotWidth,
                        scaleFactor: scaleFactor,
                        total: mergedBars.length,
                      );
                    } else {
                      // Horizontal two-finger trackpad swipe -- pan.
                      _panByPixels(-dx, plotWidth, mergedBars.length);
                    }
                  });
                }
              },
              onPointerDown: (event) {
                _dragPointerId ??= event.pointer;
                if (_dragPointerId == event.pointer) {
                  _lastDragPosition = event.position;
                }
              },
              onPointerMove: (event) {
                if (_dragPointerId != event.pointer ||
                    _lastDragPosition == null) {
                  return;
                }
                final delta = event.position - _lastDragPosition!;
                _lastDragPosition = event.position;
                if (delta.dx != 0) {
                  setState(() =>
                      _panByPixels(delta.dx, plotWidth, mergedBars.length));
                }
              },
              onPointerUp: (event) {
                if (_dragPointerId == event.pointer) {
                  _dragPointerId = null;
                  _lastDragPosition = null;
                }
              },
              onPointerCancel: (event) {
                if (_dragPointerId == event.pointer) {
                  _dragPointerId = null;
                  _lastDragPosition = null;
                }
              },
              onPointerPanZoomStart: (_) => _lastPanZoomScale = 1.0,
              onPointerPanZoomUpdate: (event) {
                setState(() {
                  final scaleDelta = event.scale / _lastPanZoomScale;
                  _lastPanZoomScale = event.scale;
                  if ((scaleDelta - 1.0).abs() > 0.001) {
                    // Trackpad pinch -- zoom anchored at the gesture position.
                    _zoomAt(
                      focalLocalX: event.localPosition.dx,
                      boxWidth: plotWidth,
                      scaleFactor: scaleDelta,
                      total: mergedBars.length,
                    );
                  }
                  if (event.panDelta.dx != 0) {
                    _panByPixels(
                        event.panDelta.dx, plotWidth, mergedBars.length);
                  }
                });
              },
              child: GestureDetector(
                onDoubleTap: () {
                  setState(() => _resetWindow(mergedBars.length));
                },
                child: Column(
                  children: [
                    SizedBox(
                      height: priceHeight,
                      child: Stack(
                        children: [
                          _chartType == ChartRenderType.candlestick
                              ? _buildCandlestickChart(
                                  mergedBars: mergedBars,
                                  minX: minX,
                                  maxX: maxX,
                                  plotMinY: plotMinY,
                                  plotMaxY: plotMaxY,
                                  labelStep: labelStep,
                                  bodyWidth: bodyWidth,
                                  lineWidth: lineWidth,
                                )
                              : _buildLineChart(
                                  mergedBars: mergedBars,
                                  minX: minX,
                                  maxX: maxX,
                                  plotMinY: plotMinY,
                                  plotMaxY: plotMaxY,
                                  labelStep: labelStep,
                                ),
                          // Current/live price line -- follows the last
                          // merged bar's close (which IS the live price
                          // once a live candle has arrived), never a
                          // separate historical candle.
                          Positioned(
                            left: 0,
                            right: _kRightAxisWidth,
                            top: yToPixel(currentPrice, priceHeight) - 0.5,
                            child: IgnorePointer(
                              child: CustomPaint(
                                size: const Size(double.infinity, 1),
                                painter: _DashedLinePainter(
                                  color: (currentPriceIsUp
                                          ? AppColors.positive
                                          : AppColors.negative)
                                      .withValues(alpha: 0.7),
                                ),
                              ),
                            ),
                          ),
                          Positioned(
                            right: 0,
                            top: (yToPixel(currentPrice, priceHeight) - 9)
                                .clamp(
                                    0.0,
                                    (priceHeight - 18)
                                        .clamp(0.0, double.infinity)),
                            child: IgnorePointer(
                              child: Container(
                                width: _kRightAxisWidth - 2,
                                padding: const EdgeInsets.symmetric(
                                    horizontal: 4, vertical: 2),
                                decoration: BoxDecoration(
                                  color: currentPriceIsUp
                                      ? AppColors.positive
                                      : AppColors.negative,
                                  borderRadius: BorderRadius.circular(3),
                                ),
                                child: Text(
                                  _formatPriceAxisLabel(currentPrice),
                                  textAlign: TextAlign.center,
                                  style: const TextStyle(
                                    fontSize: 10,
                                    fontWeight: FontWeight.w700,
                                    color: Colors.white,
                                    fontFamily: 'monospace',
                                  ),
                                ),
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: _kPriceVolumeGap),
                    SizedBox(
                      height: volumeHeight,
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(
                            child: CustomPaint(
                              size: Size(plotWidth, volumeHeight),
                              painter: _VolumePainter(
                                bars: mergedBars,
                                minX: minX,
                                maxX: maxX,
                                maxVolume: maxVolume,
                                barWidth: bodyWidth,
                              ),
                            ),
                          ),
                          SizedBox(
                            width: _kRightAxisWidth,
                            child: maxVolume > 0
                                ? Padding(
                                    padding: const EdgeInsets.only(left: 4),
                                    child: Text(
                                      _formatVolumeLabel(maxVolume),
                                      style: const TextStyle(
                                        fontSize: 9,
                                        color: AppColors.textMuted,
                                        fontFamily: 'monospace',
                                      ),
                                    ),
                                  )
                                : null,
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            );
          }),
        ),
      ],
    );
  }

  Widget _buildCandlestickChart({
    required List<PriceBar> mergedBars,
    required double minX,
    required double maxX,
    required double plotMinY,
    required double plotMaxY,
    required double labelStep,
    required double bodyWidth,
    required double lineWidth,
  }) {
    final spots = mergedBars
        .asMap()
        .entries
        .map((entry) => CandlestickSpot(
              x: entry.key.toDouble(),
              open: entry.value.open,
              high: entry.value.high,
              low: entry.value.low,
              close: entry.value.close,
            ))
        .toList();

    return CandlestickChart(
      CandlestickChartData(
        minX: minX,
        maxX: maxX,
        minY: plotMinY,
        maxY: plotMaxY,
        candlestickSpots: spots,
        gridData: _gridData(labelStep),
        titlesData: _titlesData(labelStep, mergedBars),
        borderData: FlBorderData(show: false),
        candlestickTouchData: CandlestickTouchData(
          touchTooltipData: CandlestickTouchTooltipData(
            getTooltipItems: (painter, spot, spotIndex) {
              final bar = mergedBars[spotIndex];
              return CandlestickTooltipItem(
                'O ${_formatPriceAxisLabel(bar.open)}  H ${_formatPriceAxisLabel(bar.high)}\n'
                'L ${_formatPriceAxisLabel(bar.low)}  C ${_formatPriceAxisLabel(bar.close)}\n'
                'V ${_formatVolumeLabel(bar.volume)}',
                textStyle: const TextStyle(color: Colors.white, fontSize: 10),
              );
            },
          ),
        ),
        candlestickPainter: DefaultCandlestickPainter(
          candlestickStyleProvider: (spot, _) {
            // Match project spec exactly: bullish = close >= open (fl_chart's
            // own CandlestickSpot.isUp uses strict `>`, which misclassifies a
            // doji -- close == open -- as bearish; compute it ourselves so a
            // flat bar renders bullish per the documented convention).
            final isUp = spot.close >= spot.open;
            final color = isUp ? AppColors.positive : AppColors.negative;
            return CandlestickStyle(
              lineColor: color,
              lineWidth: lineWidth,
              bodyStrokeColor: color,
              bodyStrokeWidth: 0,
              bodyFillColor: color,
              bodyWidth: bodyWidth,
              bodyRadius: 1,
            );
          },
        ),
      ),
    );
  }

  Widget _buildLineChart({
    required List<PriceBar> mergedBars,
    required double minX,
    required double maxX,
    required double plotMinY,
    required double plotMaxY,
    required double labelStep,
  }) {
    final spots = mergedBars
        .asMap()
        .entries
        .map((entry) => FlSpot(entry.key.toDouble(), entry.value.close))
        .toList();

    return LineChart(
      LineChartData(
        minX: minX,
        maxX: maxX,
        minY: plotMinY,
        maxY: plotMaxY,
        gridData: _gridData(labelStep),
        titlesData: _titlesData(labelStep, mergedBars),
        borderData: FlBorderData(show: false),
        lineTouchData: LineTouchData(
          touchTooltipData: LineTouchTooltipData(
            getTooltipItems: (touchedSpots) => touchedSpots.map((touchedSpot) {
              final index =
                  touchedSpot.x.round().clamp(0, mergedBars.length - 1);
              final bar = mergedBars[index];
              return LineTooltipItem(
                'O ${_formatPriceAxisLabel(bar.open)}  H ${_formatPriceAxisLabel(bar.high)}\n'
                'L ${_formatPriceAxisLabel(bar.low)}  C ${_formatPriceAxisLabel(bar.close)}\n'
                'V ${_formatVolumeLabel(bar.volume)}',
                const TextStyle(color: Colors.white, fontSize: 10),
              );
            }).toList(),
          ),
        ),
        lineBarsData: [
          LineChartBarData(
            spots: spots,
            isCurved: false,
            barWidth: 1.6,
            color: AppColors.accentBlue,
            dotData: const FlDotData(show: false),
            belowBarData: BarAreaData(
              show: true,
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [
                  AppColors.accentBlue.withValues(alpha: 0.18),
                  AppColors.accentBlue.withValues(alpha: 0.0),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  FlGridData _gridData(double labelStep) => FlGridData(
        show: true,
        drawVerticalLine: true,
        horizontalInterval: null,
        verticalInterval: labelStep,
        getDrawingHorizontalLine: (value) => FlLine(
            color: AppColors.border.withValues(alpha: 0.5), strokeWidth: 1),
        getDrawingVerticalLine: (value) => FlLine(
            color: AppColors.border.withValues(alpha: 0.35), strokeWidth: 1),
      );

  FlTitlesData _titlesData(double labelStep, List<PriceBar> mergedBars) =>
      FlTitlesData(
        topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
        leftTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
        rightTitles: AxisTitles(
          sideTitles: SideTitles(
            showTitles: true,
            reservedSize: _kRightAxisWidth,
            getTitlesWidget: (value, meta) => Padding(
              padding: const EdgeInsets.only(left: 4),
              child: Text(
                _formatPriceAxisLabel(value),
                style: const TextStyle(
                  fontSize: 10,
                  color: AppColors.textMuted,
                  fontFamily: 'monospace',
                ),
              ),
            ),
          ),
        ),
        bottomTitles: AxisTitles(
          sideTitles: SideTitles(
            showTitles: true,
            reservedSize: _kBottomAxisHeight,
            interval: labelStep,
            getTitlesWidget: (value, meta) {
              final index = value.round();
              if (index < 0 || index >= mergedBars.length) {
                return const SizedBox.shrink();
              }
              return Padding(
                padding: const EdgeInsets.only(top: 2),
                child: Text(
                  _formatTimeAxisLabel(
                      mergedBars[index].date, widget.timeframe),
                  style:
                      const TextStyle(fontSize: 9, color: AppColors.textMuted),
                ),
              );
            },
          ),
        ),
      );
}

class _ChartTypeToggle extends StatelessWidget {
  final ChartRenderType selected;
  final ValueChanged<ChartRenderType> onChanged;

  const _ChartTypeToggle({required this.selected, required this.onChanged});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(2),
      decoration: BoxDecoration(
        color: AppColors.surfaceElevated,
        borderRadius: BorderRadius.circular(6),
        border: Border.all(color: AppColors.border),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          _typeButton('Candlestick', ChartRenderType.candlestick),
          _typeButton('Line', ChartRenderType.line),
        ],
      ),
    );
  }

  Widget _typeButton(String label, ChartRenderType type) {
    final isSelected = selected == type;
    return GestureDetector(
      key: ValueKey('chartTypeButton_${type.name}'),
      onTap: () => onChanged(type),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
        decoration: BoxDecoration(
          color: isSelected
              ? AppColors.textPrimary.withValues(alpha: 0.1)
              : Colors.transparent,
          borderRadius: BorderRadius.circular(4),
        ),
        child: Text(
          label,
          style: TextStyle(
            fontSize: 10.5,
            fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
            color: isSelected ? AppColors.textPrimary : AppColors.textMuted,
          ),
        ),
      ),
    );
  }
}

class _ChartEmptyState extends StatelessWidget {
  const _ChartEmptyState();

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        border: Border.all(color: AppColors.border),
        borderRadius: BorderRadius.circular(8),
      ),
      child: const Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.show_chart, size: 22, color: AppColors.textMuted),
            SizedBox(height: 6),
            Text('No historical data available.',
                style: TextStyle(color: AppColors.textMuted, fontSize: 12)),
          ],
        ),
      ),
    );
  }
}

/// Draws a subtle dashed horizontal line -- used for the current/live
/// price indicator across the plot area.
class _DashedLinePainter extends CustomPainter {
  final Color color;
  const _DashedLinePainter({required this.color});

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1;
    const dashWidth = 4.0;
    const dashSpace = 3.0;
    var startX = 0.0;
    while (startX < size.width) {
      canvas.drawLine(
          Offset(startX, 0.5), Offset(startX + dashWidth, 0.5), paint);
      startX += dashWidth + dashSpace;
    }
  }

  @override
  bool shouldRepaint(covariant _DashedLinePainter oldDelegate) =>
      oldDelegate.color != color;
}

/// Draws the volume panel manually (instead of fl_chart's `BarChart`,
/// whose x-axis has no `minX`/`maxX` window concept) so its bars stay
/// pixel-aligned with the price chart above under the exact same
/// zoom/pan `minX`/`maxX` window -- both read the SAME merged bars,
/// never a separate/fabricated volume source.
class _VolumePainter extends CustomPainter {
  final List<PriceBar> bars;
  final double minX;
  final double maxX;
  final double maxVolume;
  final double barWidth;

  const _VolumePainter({
    required this.bars,
    required this.minX,
    required this.maxX,
    required this.maxVolume,
    required this.barWidth,
  });

  @override
  void paint(Canvas canvas, Size size) {
    if (maxVolume <= 0) return;
    final range = maxX - minX;
    if (range <= 0) return;
    final visibleStart = minX.floor().clamp(0, bars.length - 1);
    final visibleEnd = maxX.ceil().clamp(0, bars.length - 1);

    final upPaint = Paint()..color = AppColors.positive.withValues(alpha: 0.55);
    final downPaint = Paint()
      ..color = AppColors.negative.withValues(alpha: 0.55);

    for (var i = visibleStart; i <= visibleEnd; i++) {
      final bar = bars[i];
      final x = size.width * (i - minX) / range;
      final barHeight = (bar.volume / maxVolume) * size.height;
      final isUp = i == 0 ? true : bar.close >= bars[i - 1].close;
      canvas.drawRect(
        Rect.fromLTWH(
            x - barWidth / 2, size.height - barHeight, barWidth, barHeight),
        isUp ? upPaint : downPaint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant _VolumePainter oldDelegate) =>
      oldDelegate.bars != bars ||
      oldDelegate.minX != minX ||
      oldDelegate.maxX != maxX ||
      oldDelegate.maxVolume != maxVolume;
}
