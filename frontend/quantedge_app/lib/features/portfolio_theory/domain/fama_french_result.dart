class FamaFrenchResult {
  final double alpha;
  final double betaMarket;
  final double betaSmb;
  final double betaHml;
  final List<double> residuals;
  final List<double> predictedReturns;
  final double rSquared;
  final double adjustedRSquared;

  const FamaFrenchResult({
    required this.alpha,
    required this.betaMarket,
    required this.betaSmb,
    required this.betaHml,
    required this.residuals,
    required this.predictedReturns,
    required this.rSquared,
    required this.adjustedRSquared,
  });

  factory FamaFrenchResult.fromJson(Map<String, dynamic> json) {
    return FamaFrenchResult(
      alpha: (json['alpha'] as num).toDouble(),
      betaMarket: (json['beta_market'] as num).toDouble(),
      betaSmb: (json['beta_smb'] as num).toDouble(),
      betaHml: (json['beta_hml'] as num).toDouble(),
      residuals: (json['residuals'] as List<dynamic>)
          .map((v) => (v as num).toDouble())
          .toList(),
      predictedReturns: (json['predicted_returns'] as List<dynamic>)
          .map((v) => (v as num).toDouble())
          .toList(),
      rSquared: (json['r_squared'] as num).toDouble(),
      adjustedRSquared: (json['adjusted_r_squared'] as num).toDouble(),
    );
  }
}
