class FactorRegressionResult {
  final double alpha;
  final Map<String, double> factorLoadings;
  final List<double> residuals;
  final List<double> predictedReturns;
  final double rSquared;
  final double adjustedRSquared;

  const FactorRegressionResult({
    required this.alpha,
    required this.factorLoadings,
    required this.residuals,
    required this.predictedReturns,
    required this.rSquared,
    required this.adjustedRSquared,
  });

  factory FactorRegressionResult.fromJson(Map<String, dynamic> json) {
    return FactorRegressionResult(
      alpha: (json['alpha'] as num).toDouble(),
      factorLoadings: (json['factor_loadings'] as Map<String, dynamic>)
          .map((k, v) => MapEntry(k, (v as num).toDouble())),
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
