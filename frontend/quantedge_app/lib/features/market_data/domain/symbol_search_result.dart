class SymbolSearchResult {
  final String symbol;
  final String description;
  final String type;

  const SymbolSearchResult({
    required this.symbol,
    required this.description,
    required this.type,
  });

  factory SymbolSearchResult.fromJson(Map<String, dynamic> json) {
    return SymbolSearchResult(
      symbol: json['symbol'] as String? ?? '',
      description: json['description'] as String? ?? '',
      type: json['type'] as String? ?? '',
    );
  }
}
