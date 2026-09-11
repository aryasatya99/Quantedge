/// Domain Entity: PriceBar
///
/// Satu bar OHLCV historis, diambil dari GET /market-data/historical
/// (endpoint publik yang sudah ada -- `MassiveHistoricalMarketDataProvider`
/// di backend, dipakai di sini untuk pertama kalinya oleh Flutter).
class PriceBar {
  final DateTime date;
  final double open;
  final double high;
  final double low;
  final double close;
  final double? adjustedClose;
  final int volume;

  const PriceBar({
    required this.date,
    required this.open,
    required this.high,
    required this.low,
    required this.close,
    required this.adjustedClose,
    required this.volume,
  });

  /// Waktu presisi bar ini -- untuk interval intraday, backend selalu
  /// mengisi `timestamp` (jam/menit), lebih presisi dari `date`
  /// (day-only). Fallback ke `date` menjaga back-compat untuk DAILY.
  factory PriceBar.fromJson(Map<String, dynamic> json) {
    final timestampStr = json['timestamp'] as String?;
    return PriceBar(
      date: timestampStr != null
          ? DateTime.parse(timestampStr)
          : DateTime.parse(json['date'] as String),
      open: (json['open'] as num).toDouble(),
      high: (json['high'] as num).toDouble(),
      low: (json['low'] as num).toDouble(),
      close: (json['close'] as num).toDouble(),
      adjustedClose: (json['adjusted_close'] as num?)?.toDouble(),
      volume: json['volume'] as int,
    );
  }
}

/// Timeframe candle yang didukung -- nilainya adalah `interval` yang
/// dikirim ke GET /market-data/historical (backend) dan `timeframe`
/// yang dikirim ke WebSocket candle-subscribe (live).
enum ChartTimeframe {
  oneMinute('1m', 'ONE_MINUTE'),
  fiveMinute('5m', 'FIVE_MINUTE'),
  fifteenMinute('15m', 'FIFTEEN_MINUTE'),
  thirtyMinute('30m', 'THIRTY_MINUTE'),
  oneHour('1h', 'ONE_HOUR'),
  fourHour('4h', 'FOUR_HOUR'),
  daily('1D', 'DAILY');

  final String wsTimeframe;
  final String apiInterval;

  const ChartTimeframe(this.wsTimeframe, this.apiInterval);
}

/// Response GET /market-data/historical.
class HistoricalPrices {
  final String symbol;
  final String interval;
  final List<PriceBar> bars;

  const HistoricalPrices(
      {required this.symbol, required this.interval, required this.bars});

  factory HistoricalPrices.fromJson(Map<String, dynamic> json) {
    return HistoricalPrices(
      symbol: json['symbol'] as String,
      interval: json['interval'] as String,
      bars: (json['bars'] as List<dynamic>)
          .map((b) => PriceBar.fromJson(b as Map<String, dynamic>))
          .toList(),
    );
  }
}
