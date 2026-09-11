class Holding {
  final String id;
  final String symbol;
  final double quantity;
  final double averageBuyPrice;
  final double totalCost;

  const Holding({
    required this.id,
    required this.symbol,
    required this.quantity,
    required this.averageBuyPrice,
    required this.totalCost,
  });

  factory Holding.fromJson(Map<String, dynamic> json) {
    return Holding(
      id: json['id'] as String,
      symbol: json['symbol'] as String,
      quantity: double.parse(json['quantity'].toString()),
      averageBuyPrice: double.parse(json['average_buy_price'].toString()),
      totalCost: double.parse(json['total_cost'].toString()),
    );
  }
}
