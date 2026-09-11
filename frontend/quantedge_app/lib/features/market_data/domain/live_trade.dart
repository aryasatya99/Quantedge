/// Domain Entity: LiveTrade
///
/// Merepresentasikan satu trade real-time yang diterima lewat WebSocket
/// backend QuantEdge. Field 't', 'p', 'v', 's' adalah format ringkas
/// bawaan Finnhub yang kita teruskan apa adanya dari backend.
class LiveTrade {
  final String symbol;
  final double price;
  final double volume;
  final DateTime timestamp;

  const LiveTrade({
    required this.symbol,
    required this.price,
    required this.volume,
    required this.timestamp,
  });

  factory LiveTrade.fromJson(Map<String, dynamic> json) {
    return LiveTrade(
      symbol: json['s'] as String,
      price: (json['p'] as num).toDouble(),
      volume: (json['v'] as num).toDouble(),
      timestamp: DateTime.fromMillisecondsSinceEpoch(json['t'] as int),
    );
  }
}
