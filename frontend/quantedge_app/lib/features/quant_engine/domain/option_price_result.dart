class OptionPriceResult {
  final double price;
  final double delta;
  final double gamma;
  final double vega;
  final double theta;
  final double rho;

  const OptionPriceResult({
    required this.price,
    required this.delta,
    required this.gamma,
    required this.vega,
    required this.theta,
    required this.rho,
  });

  factory OptionPriceResult.fromJson(Map<String, dynamic> json) {
    return OptionPriceResult(
      price: (json['price'] as num).toDouble(),
      delta: (json['delta'] as num).toDouble(),
      gamma: (json['gamma'] as num).toDouble(),
      vega: (json['vega'] as num).toDouble(),
      theta: (json['theta'] as num).toDouble(),
      rho: (json['rho'] as num).toDouble(),
    );
  }
}
