class FrontierPoint {
  final double targetReturn;
  final double volatility;
  final List<double> weights;

  const FrontierPoint({
    required this.targetReturn,
    required this.volatility,
    required this.weights,
  });

  factory FrontierPoint.fromJson(Map<String, dynamic> json) {
    return FrontierPoint(
      targetReturn: (json['target_return'] as num).toDouble(),
      volatility: (json['volatility'] as num).toDouble(),
      weights: (json['weights'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
    );
  }
}
