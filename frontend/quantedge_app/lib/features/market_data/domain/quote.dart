/// Domain Entity: Quote
///
/// Merepresentasikan snapshot harga terkini suatu symbol, diambil dari
/// REST endpoint /market-data/quote/{symbol}. Dipakai sebagai nilai
/// awal sebelum update live lewat WebSocket mulai masuk.
///
/// `openPriceToday`/`highPriceToday`/`lowPriceToday`/`previousClose`/
/// `timestamp` adalah field yang SUDAH dikembalikan backend hari ini
/// (lihat market_data_router.py) tapi sebelumnya tidak di-parse di
/// sini -- ditambahkan untuk Markets (symbol detail panel), BUKAN
/// field baru dari backend.
class Quote {
  final String symbol;
  final double currentPrice;
  final double change;
  final double percentChange;
  final bool isUp;
  final double openPriceToday;
  final double highPriceToday;
  final double lowPriceToday;
  final double previousClose;
  final DateTime timestamp;

  const Quote({
    required this.symbol,
    required this.currentPrice,
    required this.change,
    required this.percentChange,
    required this.isUp,
    required this.openPriceToday,
    required this.highPriceToday,
    required this.lowPriceToday,
    required this.previousClose,
    required this.timestamp,
  });

  factory Quote.fromJson(Map<String, dynamic> json) {
    return Quote(
      symbol: json['symbol'] as String,
      currentPrice: (json['current_price'] as num).toDouble(),
      change: (json['change'] as num).toDouble(),
      percentChange: (json['percent_change'] as num).toDouble(),
      isUp: json['is_up'] as bool,
      openPriceToday: (json['open_price_today'] as num).toDouble(),
      highPriceToday: (json['high_price_today'] as num).toDouble(),
      lowPriceToday: (json['low_price_today'] as num).toDouble(),
      previousClose: (json['previous_close'] as num).toDouble(),
      timestamp: DateTime.parse(json['timestamp'] as String).toLocal(),
    );
  }
}
