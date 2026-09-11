/// Domain Entity: LiveCandle
///
/// Satu candle OHLCV live, dikirim backend (`LiveCandleAggregator`)
/// HANYA dari trade REAL yang benar-benar masuk lewat WebSocket -- tidak
/// pernah dibangun/diinterpolasi di sisi client. `closed == true` berarti
/// bucket waktu ini sudah final (trade berikutnya membuka bucket baru);
/// `closed == false` berarti candle masih terbentuk dan bisa terus
/// berubah high/low/close-nya seiring trade baru masuk.
class LiveCandle {
  final String symbol;
  final String timeframe;
  final DateTime bucketStart;
  final double open;
  final double high;
  final double low;
  final double close;
  final double volume;
  final bool closed;

  const LiveCandle({
    required this.symbol,
    required this.timeframe,
    required this.bucketStart,
    required this.open,
    required this.high,
    required this.low,
    required this.close,
    required this.volume,
    required this.closed,
  });

  factory LiveCandle.fromJson(Map<String, dynamic> json) {
    return LiveCandle(
      symbol: json['symbol'] as String,
      timeframe: json['timeframe'] as String,
      bucketStart: DateTime.fromMillisecondsSinceEpoch(json['t'] as int),
      open: (json['o'] as num).toDouble(),
      high: (json['h'] as num).toDouble(),
      low: (json['l'] as num).toDouble(),
      close: (json['c'] as num).toDouble(),
      volume: (json['v'] as num).toDouble(),
      closed: json['closed'] as bool? ?? false,
    );
  }
}
