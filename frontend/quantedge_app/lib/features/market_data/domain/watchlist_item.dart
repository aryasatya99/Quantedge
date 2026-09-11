class WatchlistItem {
  final String id;
  final String symbol;
  final DateTime addedAt;

  const WatchlistItem({
    required this.id,
    required this.symbol,
    required this.addedAt,
  });

  factory WatchlistItem.fromJson(Map<String, dynamic> json) {
    return WatchlistItem(
      id: json['id'] as String,
      symbol: json['symbol'] as String,
      addedAt: DateTime.parse(json['added_at'] as String),
    );
  }
}
