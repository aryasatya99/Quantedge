/// Domain Model: Black-Litterman
///
/// Cerminan langsung dari backend RunBlackLittermanResponseSchema
/// (POST /portfolio-theory/black-litterman) -- equilibrium_returns/
/// posterior_returns SEPENUHNYA dihitung backend (BlackLittermanService),
/// TIDAK dihitung ulang di Flutter.
library;

class BlackLittermanView {
  final String symbol;
  final double viewReturn;
  final double confidence;

  const BlackLittermanView({
    required this.symbol,
    required this.viewReturn,
    required this.confidence,
  });

  Map<String, dynamic> toJson() => {
        'symbol': symbol,
        'view_return': viewReturn,
        'confidence': confidence,
      };

  factory BlackLittermanView.fromJson(Map<String, dynamic> json) {
    return BlackLittermanView(
      symbol: json['symbol'] as String,
      viewReturn: (json['view_return'] as num).toDouble(),
      confidence: (json['confidence'] as num).toDouble(),
    );
  }
}

class BlackLittermanResult {
  final List<String> symbols;
  final List<double> equilibriumWeights;
  final List<double> equilibriumReturns;
  final List<double> posteriorReturns;
  final double riskAversion;
  final double tau;
  final List<BlackLittermanView> views;
  final List<double> weights;
  final double expectedReturn;
  final double volatility;
  final double sharpeRatio;

  const BlackLittermanResult({
    required this.symbols,
    required this.equilibriumWeights,
    required this.equilibriumReturns,
    required this.posteriorReturns,
    required this.riskAversion,
    required this.tau,
    required this.views,
    required this.weights,
    required this.expectedReturn,
    required this.volatility,
    required this.sharpeRatio,
  });

  factory BlackLittermanResult.fromJson(Map<String, dynamic> json) {
    return BlackLittermanResult(
      symbols:
          (json['symbols'] as List<dynamic>).map((e) => e as String).toList(),
      equilibriumWeights: (json['equilibrium_weights'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      equilibriumReturns: (json['equilibrium_returns'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      posteriorReturns: (json['posterior_returns'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      riskAversion: (json['risk_aversion'] as num).toDouble(),
      tau: (json['tau'] as num).toDouble(),
      views: (json['views'] as List<dynamic>)
          .map((e) => BlackLittermanView.fromJson(e as Map<String, dynamic>))
          .toList(),
      weights: (json['weights'] as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList(),
      expectedReturn: (json['expected_return'] as num).toDouble(),
      volatility: (json['volatility'] as num).toDouble(),
      sharpeRatio: (json['sharpe_ratio'] as num).toDouble(),
    );
  }
}
